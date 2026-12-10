package hub

import (
	"context"
	"errors"
	"strconv"
	"strings"

	"github.com/redis/go-redis/v9"
)

// LocalBroker works inside one process: perfect for development and tests.
type LocalBroker struct {
	ch chan envelope
}

type envelope struct {
	roomID int64
	data   []byte
}

func NewLocalBroker() *LocalBroker {
	return &LocalBroker{ch: make(chan envelope, 1024)}
}

func (b *LocalBroker) Publish(ctx context.Context, roomID int64, data []byte) error {
	select {
	case b.ch <- envelope{roomID, data}:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

func (b *LocalBroker) Subscribe(ctx context.Context, deliver func(int64, []byte)) error {
	for {
		select {
		case e := <-b.ch:
			deliver(e.roomID, e.data)
		case <-ctx.Done():
			return ctx.Err()
		}
	}
}

// RedisBroker lets many server instances share messages through Redis Pub/Sub.
type RedisBroker struct {
	rdb *redis.Client
}

const channelPrefix = "chat:room:"

func NewRedisBroker(rdb *redis.Client) *RedisBroker { return &RedisBroker{rdb: rdb} }

func (b *RedisBroker) Publish(ctx context.Context, roomID int64, data []byte) error {
	return b.rdb.Publish(ctx, channelPrefix+strconv.FormatInt(roomID, 10), data).Err()
}

func (b *RedisBroker) Subscribe(ctx context.Context, deliver func(int64, []byte)) error {
	sub := b.rdb.PSubscribe(ctx, channelPrefix+"*")
	defer sub.Close()
	if _, err := sub.Receive(ctx); err != nil { // wait for the subscription to be confirmed
		return err
	}
	ch := sub.Channel()
	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case m, ok := <-ch:
			if !ok {
				return errors.New("redis subscription closed")
			}
			id, err := strconv.ParseInt(strings.TrimPrefix(m.Channel, channelPrefix), 10, 64)
			if err != nil {
				continue
			}
			deliver(id, []byte(m.Payload))
		}
	}
}
