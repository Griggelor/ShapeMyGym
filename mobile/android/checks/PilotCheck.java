package de.shapemygym.club;

import com.sun.source.util.JavacTask;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaFileObject;
import javax.tools.ToolProvider;

/** Optionale JDK-Probe, niemals Bestandteil des App-Moduls. */
public final class PilotCheck {
    private static int checks;
    private static void require(boolean valid) {
        checks++;
        if (!valid) throw new AssertionError("Probe " + checks);
    }

    private static void invalid(Runnable operation) {
        boolean failed = false;
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            failed = true;
        }
        require(failed);
    }

    private static void parse() throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        List<Path> files = new ArrayList<>();
        try (var tree = Files.walk(Path.of("app/src"));
                var manager = compiler.getStandardFileManager(diagnostics, null, null)) {
            tree.filter(p -> p.toString().endsWith(".java")).forEach(files::add);
            require(files.size() >= 6);
            var options = List.of("-source", "17", "-proc:none");
            var task = (JavacTask) compiler.getTask(null, manager, diagnostics,
                    options, null, manager.getJavaFileObjectsFromPaths(files));
            task.parse();
        }
        for (var problem : diagnostics.getDiagnostics()) {
            if (problem.getKind() == Diagnostic.Kind.ERROR) throw new AssertionError(problem);
        }
        System.out.println("Java-17-Syntax geprueft: " + files.size() + " Dateien");
    }

    public static void main(String[] args) throws Exception {
        parse();
        require(PilotPolicy.MAX_PHOTO == 12 * 1024 * 1024);
        for (String type : List.of("image/png", "image/jpeg", "image/webp"))
            require(PilotPolicy.photoType(type));
        for (String type : List.of("", "image/gif", "image/svg+xml", "text/html", "image/png;evil"))
            require(!PilotPolicy.photoType(type));
        require(!PilotPolicy.photoType(null));
        for (int[] shape : new int[][]{{3200,2400,320,240}, {2400,3200,240,320},
                {1920,1080,320,180}, {6000,6000,240,240}, {1,12288,1,320}, {24,13,24,13}}) {
            int[] size = PilotPolicy.preview(shape[0], shape[1]);
            require(size[0] == shape[2] && size[1] == shape[3]);
        }
        invalid(() -> PilotPolicy.preview(0, 100));
        invalid(() -> PilotPolicy.preview(1, -1));
        invalid(() -> PilotPolicy.preview(1, 12289));
        invalid(() -> PilotPolicy.preview(6001, 6000));
        invalid(() -> PilotPolicy.preview(Integer.MAX_VALUE, Integer.MAX_VALUE));
        for (var p : List.of("0", "1023", "65536", "5000.0", "1234/", " 6000", "01234",
                "30000000000000", "+8000", "127.0.0.1:1024", "http://localhost", "3000\n"))
            require(PilotPolicy.port(p) == -1);
        for (int p : List.of(1024, 42000, 65535))
            require(PilotPolicy.port(String.valueOf(p)) == p);
        invalid(() -> PilotPolicy.origin(0));
        invalid(() -> PilotPolicy.origin(65536));
        for (var op : List.of("link","signin","logout","home","ticket","receipt","booking",
                "calendar","inbox","message","read","followup","workout","logWorkout","progress",
                "privacy","exportData","deletion")) {
            require(PilotPolicy.endpoint(54000, op).equals("https://127.0.0.1:54000/v1/" + op));
            require(PilotPolicy.bodyLimit(op) == ("message".equals(op) ? 344064 : 32768));
            require(PilotPolicy.login(op) == List.of("link", "signin").contains(op));
        }
        for (var op : List.of("", "../home","home?q=1","home/","admin","http://localhost",
                "link\n", "signin#x", "file", "boot", "exit", "HOME"))
            invalid(() -> PilotPolicy.endpoint(54000, op));
        String host = PilotPolicy.ORIGIN;
        require("club/index.html".equals(PilotPolicy.asset("GET", PilotPolicy.INDEX, true)));
        require(PilotPolicy.asset("POST", PilotPolicy.INDEX, true) == null);
        require(PilotPolicy.asset("GET", PilotPolicy.INDEX, false) == null);
        for (var asset : List.of("shell.js", "sample311.js", "workout.css", "icon.svg")) {
            var url = host + "/static/" + asset;
            require(("club/static/" + asset).equals(PilotPolicy.asset("GET", url, false)));
            require(PilotPolicy.asset("GET", url, true) == null);
            require(PilotPolicy.asset("POST", url, false) == null);
        }
        for (var url : List.of("file:///static/x.js", "https://127.0.0.1/static/x.js",
                host + ".example.org/static/x.js", host + "@example.org/static/x.js",
                host + "/static/../x.js", host + "/static/a%2Fb.js", host + "/static/x.html",
                host + "/static/x.js?query", host + "/static/x.js#fragment", host + "/static/.x.js",
                host + "/static/y/z.js", host + ":443/static/x.js")) {
            require(PilotPolicy.asset("GET", url, false) == null);
            require(PilotPolicy.asset("GET", url, true) == null);
        }
        String sample = "aB_4-".repeat(8) + "xyz";
        var session = new PilotPolicy.Session();
        require(session.key(0) == null);
        session.accept(sample, 3600, 1000);
        require(sample.equals(session.key(3600999)));
        require(session.remaining(3600999) == 1);
        require(session.key(3601000) == null);
        require(session.key(1000) == null);
        session.accept(sample, 1, 200);
        require(session.remaining(200) == 1000);
        session.clear();
        require(session.key(201) == null);
        invalid(() -> session.accept(sample, 0, 0));
        invalid(() -> session.accept(sample, 3601, 0));
        invalid(() -> session.accept(sample, Integer.MAX_VALUE, 0));
        invalid(() -> session.accept(sample + "x", 1, 0));
        invalid(() -> session.accept(sample.substring(1) + "\n", 1, 0));
        require(session.remaining(500) == 0);
        // Auswahl, Kontowechsel und Ablauf während des Systemdialogs.
        byte[] current = {1, 2};
        var export = new PilotPolicy.PendingExport(311, 7, current);
        require(export.code == 311 && export.take(7, true) == current);
        require(export.take(7, true) == null && current[0] == 1);
        byte[] expired = {3, 4};
        session.accept(sample, 1, 1000);
        var delayed = new PilotPolicy.PendingExport(312, 7, expired);
        require(delayed.take(7, session.remaining(2000) > 0) == null);
        require(expired[0] == 0 && expired[1] == 0);
        byte[] other = {5, 6};
        var previous = new PilotPolicy.PendingExport(313, 7, other);
        require(previous.take(8, true) == null && previous.take(7, true) == null);
        require(other[0] == 0 && other[1] == 0);
        byte[] cancelled = {7, 8};
        var aborted = new PilotPolicy.PendingExport(314, 8, cancelled);
        aborted.cancel();
        require(aborted.take(8, true) == null && cancelled[0] == 0 && cancelled[1] == 0);
        System.out.println("Pilotpruefungen erfolgreich: " + checks);
    }
}
