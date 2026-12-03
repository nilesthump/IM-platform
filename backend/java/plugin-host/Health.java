package im.platform.pluginhost;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;
import org.springframework.web.bind.annotation.*;
@SpringBootConfiguration
@EnableAutoConfiguration(exclude=DataSourceAutoConfiguration.class)
@RestController
public class Health {
    private final WasmWorker worker = new WasmWorker();
    @PostMapping("/__wasm/run")
    public org.springframework.http.ResponseEntity<?> run(jakarta.servlet.http.HttpServletRequest request) throws Exception {
        return worker.run(request);
    }
    @jakarta.annotation.PreDestroy public void stop() throws InterruptedException { worker.close(); }
    @GetMapping("/__infra/health") public String health(){return "profile=java role=plugin-host";}
}
