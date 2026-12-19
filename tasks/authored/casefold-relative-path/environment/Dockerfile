FROM golang:1.24-bookworm

ENV GOPROXY=off GOTOOLCHAIN=local GOFLAGS=-mod=mod

WORKDIR /app
COPY app/ /app/pathfold/
WORKDIR /app/pathfold
