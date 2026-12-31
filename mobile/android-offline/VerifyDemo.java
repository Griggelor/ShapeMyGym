/* Unabhängige JDK-Prüfung unserer einmalig signierten Labor-APK. Kein allgemeiner APK-Parser.
 * Siehe AOSP „APK signature scheme v2“. Nur selbst gebaute Testpakete prüfen. */
import java.io.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.*;
import java.util.jar.*;
import java.util.zip.ZipEntry;

public final class VerifyDemo {
    static void require(boolean valid, String text) {
        if (!valid) throw new IllegalStateException(text);
    }
    static ByteBuffer little(byte[] data) {
        return ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
    }
    static byte[] read(ByteBuffer input, int length) {
        require(length >= 0 && length <= input.remaining(), "Länge");
        byte[] bytes = new byte[length];
        input.get(bytes);
        return bytes;
    }
    static byte[] field(ByteBuffer input) { return read(input, input.getInt()); }
    static ByteBuffer part(ByteBuffer input) { return little(field(input)); }
    static void empty(ByteBuffer input) { require(!input.hasRemaining(), "Zusatzdaten"); }
    static ByteBuffer only(ByteBuffer list) {
        var item = part(list);
        empty(list);
        return item;
    }
    static byte[] value(ByteBuffer item) {
        require(item.getInt() == 0x0103, "Signaturverfahren");
        byte[] bytes = field(item);
        empty(item);
        return bytes;
    }
    static byte[] le32(int n) { return little(new byte[4]).putInt(n).array(); }
    static byte[] hash(byte[] raw, int start, int cd, int eocd) throws Exception {
        byte[] tail = Arrays.copyOfRange(raw, eocd, raw.length);
        little(tail).putInt(16, start);
        var output = new ByteArrayOutputStream();
        var sha = MessageDigest.getInstance("SHA-256");
        for (byte[] block : List.of(Arrays.copyOfRange(raw, 0, start),
                                    Arrays.copyOfRange(raw, cd, eocd), tail)) {
            for (int i = 0; i < block.length; i += 1048576) {
                int n = Math.min(1048576, block.length - i);
                sha.update((byte)0xa5);
                sha.update(le32(n));
                sha.update(block, i, n);
                output.write(sha.digest());
            }
        }
        sha.update((byte)0x5a);
        sha.update(le32(output.size()/32));
        return sha.digest(output.toByteArray());
    }
    static X509Certificate v2(byte[] file) throws Exception {
        var b = little(file);
        int end = file.length - 22;
        require(b.getInt(end) == 0x06054b50 && b.getShort(end + 20) == 0, "ZIP-Ende");
        int cd = b.getInt(end + 16);
        require(cd + b.getInt(end + 12) == end && b.getInt(cd) == 0x02014b50, "Verzeichnis");
        long count = b.getLong(cd - 24);
        require(count >= 32 && count < cd - 8 &&
                new String(file, cd - 16, 16, StandardCharsets.US_ASCII).equals("APK Sig Block 42"), "APK-Block");
        int offset = cd - 8 - (int)count;
        b.position(offset);
        require(b.getLong() == count && b.getLong() == count - 32, "Blockgrenzen");
        require(b.getInt() == 0x7109871a, "v2");
        var signer = only(part(b));
        require(b.position() == cd - 24, "Abschluss");
        byte[] data = field(signer);
        byte[] signature = value(only(part(signer)));
        byte[] publicKey = field(signer);
        empty(signer);
        ByteBuffer signed = little(data);
        byte[] digest = value(only(part(signed)));
        var chain = part(signed);
        byte[] encoded = field(chain);
        empty(chain);
        empty(part(signed));
        empty(signed);
        var cert = (X509Certificate) CertificateFactory.getInstance("X.509")
                    .generateCertificate(new ByteArrayInputStream(encoded));
        require(Arrays.equals(cert.getPublicKey().getEncoded(), publicKey), "Öffentlicher Schlüssel");
        cert.checkValidity();
        cert.verify(cert.getPublicKey());
        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(cert);
        verifier.update(data);
        require(verifier.verify(signature), "Signatur");
        require(MessageDigest.isEqual(digest, hash(file, offset, cd, end)), "Inhaltsprüfung");
        return cert;
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("Genau eine eigene Test-APK angeben");
        var file = Path.of(args[0]);
        require(Files.size(file) < 16 * 1024 * 1024, "Dateigröße");
        byte[] data = Files.readAllBytes(file);
        X509Certificate cert = v2(data);
        int checked = 0;
        Set<String> names = new HashSet<>();
        try (JarFile jar = new JarFile(file.toFile(), true)) {
            for (JarEntry entry : Collections.list(jar.entries())) {
                String name = entry.getName();
                require(names.add(name) && entry.getMethod() == ZipEntry.STORED, "ZIP-Einträge");
                try (var stream = jar.getInputStream(entry)) {
                    stream.transferTo(OutputStream.nullOutputStream());
                }
                if (!name.startsWith("META-INF/")) {
                    var chain = entry.getCertificates();
                    require(chain != null && chain.length == 1 && cert.equals(chain[0]), "JAR-Signatur");
                    checked++;
                }
            }
        }
        require(names.equals(Set.of("AndroidManifest.xml", "classes.dex", "resources.arsc",
                "META-INF/MANIFEST.MF", "res/drawable-nodpi/club_mark.png",
                "assets/club/index.html", "META-INF/SMG.RSA", "META-INF/SMG.SF")), "Pflichtdateien");
        Set<String> streamed = new HashSet<>();
        try (JarInputStream input = new JarInputStream(Files.newInputStream(file), true)) {
            require(input.getManifest() != null, "Manifest am Archivanfang");
            for (JarEntry entry; (entry = input.getNextJarEntry()) != null;) {
                input.transferTo(OutputStream.nullOutputStream());
                if (entry.getName().startsWith("META-INF/")) continue;
                var chain = entry.getCertificates();
                require(chain != null && chain.length == 1 && cert.equals(chain[0]), "JAR-Datenstrom");
                require(names.contains(entry.getName()) && streamed.add(entry.getName()), "Dateiabgleich");
            }
        }
        require(streamed.size() == checked, "Dateizahl im Datenstrom");
        System.out.println("JAR v1 und APK v2 geprüft, signierte Dateien " + checked);
        System.out.println("Zertifikat SHA-256 " + HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(cert.getEncoded())));
    }
}
