package im.platform.core.registry;

import im.platform.shared.authsupport.ApiFailure;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

final class RegistryVolume {
    private static Path root() {
        return Path.of(System.getenv().getOrDefault("IM_REGISTRY_VOLUME", "/var/lib/im/registry"));
    }

    private static ApiFailure damaged() {
        return new ApiFailure(500, "REGISTRY_CONTENT_DAMAGED", "Registry content is damaged.");
    }

    static byte[] read(String hash) throws IOException {
        if (!hash.matches("[0-9a-fA-F]{64}")) throw damaged();
        hash = hash.toLowerCase(java.util.Locale.ROOT);
        Path dir = root();
        if (!Files.readAttributes(dir, BasicFileAttributes.class).isDirectory())
            throw new IOException("Invalid Registry volume");
        Path entry = dir.resolve(hash);
        try {
            if (!Files.readAttributes(entry, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS).isRegularFile())
                throw damaged();
        } catch (NoSuchFileException absent) {
            throw damaged();
        }
        byte[] bytes;
        try (var blob = Files.newInputStream(entry, LinkOption.NOFOLLOW_LINKS)) {
            bytes = blob.readAllBytes();
        }
        if (!RegistryPackage.hash(bytes).equals(hash)) throw damaged();
        return bytes;
    }

    private record Temp(Path path) implements AutoCloseable {
        public void close() throws IOException {
            Files.delete(path);
        }
    }

    static void publish(String hash, byte[] bytes) throws IOException {
        Path dir = root();
        try (var tmp = new Temp(Files.createTempFile(dir, ".publishing-", ""))) {
            try (var file = FileChannel.open(tmp.path, StandardOpenOption.WRITE)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) file.write(buffer);
                file.force(true);
            }
            try {
                Files.createLink(dir.resolve(hash), tmp.path);
            } catch (FileAlreadyExistsException present) {
                /* A competing publication or an orphan must pass the reread below. */
            }
            try (var directory = FileChannel.open(dir, StandardOpenOption.READ)) {
                directory.force(true);
            }
            try {
                read(hash);
            } catch (ApiFailure mismatch) {
                throw new IOException("Published Registry content failed verification", mismatch);
            }
        }
    }
}
