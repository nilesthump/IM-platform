package im.platform.shared.transport;

import jakarta.servlet.ServletException;
import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;

import java.io.IOException;
import java.util.regex.Pattern;

/** Permit a percent-encoded slash only as data in the last segment of the given GET route. */
public final class EncodedSlashSegment implements WebServerFactoryCustomizer<TomcatServletWebServerFactory> {
    private static final Pattern SLASH = Pattern.compile("%2[fF]");
    private final Pattern rawPath;

    public EncodedSlashSegment(String rawPath) {
        this.rawPath = Pattern.compile(rawPath);
    }

    @Override
    public void customize(TomcatServletWebServerFactory factory) {
        factory.addConnectorCustomizers(connector -> connector.setEncodedSolidusHandling("passthrough"));
        factory.addEngineValves(new ValveBase(true) {
            @Override
            public void invoke(Request request, Response response) throws IOException, ServletException {
                String path = request.getRequestURI();
                var slash = SLASH.matcher(path);
                if (slash.find() && (!"GET".equals(request.getMethod())
                        || slash.start() < path.lastIndexOf('/') || !rawPath.matcher(path).matches())) {
                    response.sendError(400);
                    return;
                }
                getNext().invoke(request, response);
            }
        });
    }
}
