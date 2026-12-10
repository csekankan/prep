.PHONY: run test lint build up down

run:
	DATABASE_URL=postgres://chat:chat@localhost:5432/chat?sslmode=disable \
	JWT_SECRET=dev-secret-that-is-at-least-32-characters \
	go run ./cmd/chat

test:
	go test -race -cover ./...

lint:
	go vet ./...

build:
	CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o bin/chat ./cmd/chat

up:
	docker compose up --build

down:
	docker compose down
