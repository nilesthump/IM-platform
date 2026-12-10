FROM maven:3.9.15-eclipse-temurin-25 AS build
WORKDIR /src
COPY pom.xml Main.java ./
COPY core/auth/*.java core/auth/
COPY core/im/*.java core/im/
COPY core/registry/*.java core/registry/
COPY gateway/auth/*.java gateway/auth/
COPY plugin-host/*.java plugin-host/
COPY shared/authsupport/*.java shared/authsupport/
COPY shared/transport/*.java shared/transport/
COPY tests/auth/*.java tests/auth/
RUN mvn -B -Dim.build.dir=/build package

FROM eclipse-temurin:25-jre-alpine AS app
WORKDIR /app
COPY --from=build /build/java-profile-1.0.0.jar app.jar
ENV IM_CONFIG_FILE=/run/im-config/config.json
ENTRYPOINT ["java", "-jar", "app.jar"]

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
