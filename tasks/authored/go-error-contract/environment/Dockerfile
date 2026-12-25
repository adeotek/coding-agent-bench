FROM golang:1.24-bookworm

ENV GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod

WORKDIR /app
COPY app/ /app/orders/
WORKDIR /app/orders
RUN go build ./...
