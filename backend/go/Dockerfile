FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /im-go .

FROM alpine:3.21 AS app
COPY --from=build /im-go /im-go
ENTRYPOINT ["/im-go"]

FROM rust:1.97-slim-bookworm AS worker-build
WORKDIR /worker
COPY --from=worker-source Cargo.toml Cargo.lock ./
COPY --from=worker-source src ./src
RUN target="$(rustc -vV | sed -n 's/^host: //p')" && \
    RUSTFLAGS="-C target-feature=+crt-static" cargo build --locked --target "$target" && \
    install -s "target/$target/debug/wasm-worker" /usr/local/bin/im-wasm-worker

FROM app AS plugin-host
COPY --from=worker-build /usr/local/bin/im-wasm-worker /usr/local/bin/im-wasm-worker

FROM app AS default-role
