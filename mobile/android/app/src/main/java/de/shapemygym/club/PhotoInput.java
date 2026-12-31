package de.shapemygym.club;

import android.content.ContentResolver;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorSpace;
import android.graphics.ImageDecoder;
import android.graphics.Paint;
import android.graphics.Rect;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
import android.util.Base64;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.util.Arrays;

/** Die Systemkamera liefert nur ein Vorschaubild. Keine Dateipfade oder Metadaten in die WebView geben. */
final class PhotoInput {
    private PhotoInput() {}

    static Intent picker(boolean camera) {
        if (camera) return new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        return new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("image/*")
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/jpeg", "image/png", "image/webp"})
                .putExtra(Intent.EXTRA_LOCAL_ONLY, true)
                .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, false);
    }

    /** Für den Hintergrundthread. Eine ungültige oder abgebrochene Auswahl gibt kein Bild zurück. */
    static String read(ContentResolver resolver, Intent result, boolean camera) {
        try {
            Bitmap source = camera ? thumbnail(result) : selected(resolver, result);
            if (source == null) return null;
            try {
                return preview(source);
            } finally {
                source.recycle();
            }
        } catch (IOException | RuntimeException | OutOfMemoryError badImage) {
            return null;
        }
    }

    @SuppressWarnings("deprecation")
    private static Bitmap thumbnail(Intent result) {
        Bitmap image = Build.VERSION.SDK_INT >= 33 ? result.getParcelableExtra("data", Bitmap.class) :
                result.getParcelableExtra("data");
        if (image != null && (image.getWidth() > 2048 || image.getHeight() > 2048 ||
                image.getAllocationByteCount() > 16 * 1024 * 1024)) {
            image.recycle();
            return null;
        }
        return image;
    }

    private static Bitmap selected(ContentResolver resolver, Intent result) throws IOException {
        Uri uri = result.getData();
        if (uri == null || !ContentResolver.SCHEME_CONTENT.equals(uri.getScheme()) ||
                uri.getAuthority() == null || uri.getAuthority().isEmpty() || uri.toString().length() > 4096 ||
                (result.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION) == 0 ||
                (result.getClipData() != null && (result.getClipData().getItemCount() != 1 ||
                        !uri.equals(result.getClipData().getItemAt(0).getUri()))) ||
                !PilotPolicy.photoType(resolver.getType(uri))) return null;

        // Auch bei unbekannter oder falscher Dateigröße nur bis zur festen Grenze einlesen.
        byte[] bytes = new byte[PilotPolicy.MAX_PHOTO];
        try (InputStream input = resolver.openInputStream(uri)) {
            if (input == null) return null;
            int size = 0;
            while (size < bytes.length) {
                int n = input.read(bytes, size, bytes.length - size);
                if (n < 0) break;
                if (n == 0) return null;
                size += n;
            }
            if (size == 0 || (size == bytes.length && input.read() != -1)) return null;
            // ImageDecoder berücksichtigt EXIF bei der Dekodierung. Bereits im Decoder verkleinern.
            var source = ImageDecoder.createSource(ByteBuffer.wrap(bytes, 0, size));
            return ImageDecoder.decodeBitmap(source, (decoder, info, ignored) -> {
                if (!PilotPolicy.photoType(info.getMimeType()) || info.isAnimated())
                    throw new IllegalArgumentException();
                int[] target = PilotPolicy.preview(info.getSize().getWidth(), info.getSize().getHeight());
                decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                decoder.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB));
                decoder.setTargetSize(target[0], target[1]);
            });
        } finally {
            Arrays.fill(bytes, (byte) 0);
        }
    }

    private static String preview(Bitmap source) {
        int[] target = PilotPolicy.preview(source.getWidth(), source.getHeight());
        Bitmap small = Bitmap.createBitmap(target[0], target[1], Bitmap.Config.ARGB_8888);
        try {
            Canvas canvas = new Canvas(small);
            canvas.drawColor(Color.WHITE);
            canvas.drawBitmap(source, null, new Rect(0, 0, target[0], target[1]),
                    new Paint(Paint.FILTER_BITMAP_FLAG));
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            if (!small.compress(Bitmap.CompressFormat.JPEG, 90, out) || out.size() > 512 * 1024) return null;
            return "data:image/jpeg;base64," + Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP);
        } finally {
            small.recycle();
        }
    }
}
