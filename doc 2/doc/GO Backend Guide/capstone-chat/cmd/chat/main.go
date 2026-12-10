package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/redis/go-redis/v9"
	"golang.org/x/sync/errgroup"

	"example.com/chat/internal/auth"
	"example.com/chat/internal/config"
	"example.com/chat/internal/httpapi"
	"example.com/chat/internal/hub"
	"example.com/chat/internal/store"
)

var version = "dev" // set with -ldflags "-X main.version=..."

func main() {
	log := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	if err := run(log); err != nil {
		log.Error("fatal", "err", err)
		os.Exit(1)
	}
}

func run(log *slog.Logger) error {
	cfg, err := config.Load()
	if err != nil {
		return err
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	st, err := store.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		return fmt.Errorf("postgres: %w", err)
	}
	defer st.Close()
	if err := st.Migrate(ctx); err != nil {
		return fmt.Errorf("migrate: %w", err)
	}

	var broker hub.Broker = hub.NewLocalBroker()
	if cfg.RedisAddr != "" {
		rdb := redis.NewClient(&redis.Options{Addr: cfg.RedisAddr})
		defer rdb.Close()
		if err := rdb.Ping(ctx).Err(); err != nil {
			return fmt.Errorf("redis: %w", err)
		}
		broker = hub.NewRedisBroker(rdb)
	}
	chatHub := hub.New(broker)

	api := httpapi.New(st, auth.NewTokens(cfg.JWTSecret, cfg.TokenTTL), chatHub, log, cfg.AllowedOrigins)
	srv := &http.Server{
		Addr:              cfg.Addr,
		Handler:           api.Routes(),
		ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout:       120 * time.Second,
		// No ReadTimeout/WriteTimeout: they would cut off long-lived WebSocket connections.
		// Each socket enforces its own write timeout and ping instead.
	}

	hubCtx, stopHub := context.WithCancel(context.Background())
	defer stopHub()

	g, gctx := errgroup.WithContext(ctx)

	g.Go(func() error {
		if err := chatHub.Run(hubCtx); !errors.Is(err, context.Canceled) {
			return fmt.Errorf("hub: %w", err)
		}
		return nil
	})

	g.Go(func() error {
		log.Info("listening", "addr", cfg.Addr, "version", version, "redis", cfg.RedisAddr != "")
		if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
			return err
		}
		return nil
	})

	g.Go(func() error {
		<-gctx.Done() // SIGTERM, Ctrl+C, or another goroutine failed
		log.Info("shutting down")
		api.SetReady(false)

		shutdownCtx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
		defer cancel()
		defer stopHub() // keep delivering until the sockets are closed

		if err := srv.Shutdown(shutdownCtx); err != nil { // finish in-flight REST requests
			return err
		}
		return api.CloseSockets(shutdownCtx) // then move WebSocket clients elsewhere
	})

	return g.Wait()
}
