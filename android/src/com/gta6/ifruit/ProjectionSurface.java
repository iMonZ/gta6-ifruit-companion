package com.gta6.ifruit;

import android.graphics.Bitmap;
import android.graphics.SurfaceTexture;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLExt;
import android.opengl.EGLSurface;
import android.os.Handler;
import android.view.Surface;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

import static android.opengl.EGL14.*;
import static android.opengl.GLES11Ext.GL_TEXTURE_EXTERNAL_OES;
import static android.opengl.GLES30.*;

/** MediaProjection -> external texture -> fitted GPU image -> codec surface.
 * All callbacks, EGL bindings and object lifetimes belong to the share worker. */
final class ProjectionSurface implements AutoCloseable {
    private static final int W = ShareFrames.WIDTH, H = ShareFrames.HEIGHT;
    private static final int RECORDABLE = 0x3142;
    private final ShareFrames fit;
    private EGLDisplay display = EGL_NO_DISPLAY;
    private EGLContext context = EGL_NO_CONTEXT;
    private EGLConfig config;
    private EGLSurface idle = EGL_NO_SURFACE, window = EGL_NO_SURFACE;
    private SurfaceTexture source;
    private Surface capture, codec;
    private final int[] textures = new int[3], targets = new int[2], result = new int[1];
    private final float[] matrix = new float[16];
    private final FloatBuffer quad = ByteBuffer.allocateDirect(8 * Float.BYTES)
            .order(ByteOrder.nativeOrder()).asFloatBuffer();
    private int scale, compare, blit, transform, query, current = -1;
    private boolean pending;
    private ByteBuffer still;

    ProjectionSurface(ShareFrames fit, Handler worker, Runnable wake) {
        this.fit = fit;
        try {
            display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
            check(display != EGL_NO_DISPLAY && eglInitialize(display, null, 0, null, 0));
            EGLConfig[] configs = new EGLConfig[1];
            int[] attributes = {
                EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8,
                EGL_SURFACE_TYPE, EGL_WINDOW_BIT | EGL_PBUFFER_BIT,
                EGL_RENDERABLE_TYPE, 0x40, // EGL_OPENGL_ES3_BIT
                RECORDABLE, EGL_TRUE, EGL_NONE
            };
            check(eglChooseConfig(display, attributes, 0, configs, 0, 1, result, 0) && result[0] > 0);
            config = configs[0];
            context = eglCreateContext(display, config, EGL_NO_CONTEXT,
                    new int[]{EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE}, 0);
            check(context != EGL_NO_CONTEXT);
            idle = eglCreatePbufferSurface(display, config,
                    new int[]{EGL_WIDTH, W, EGL_HEIGHT, H, EGL_NONE}, 0);
            check(idle != EGL_NO_SURFACE && eglMakeCurrent(display, idle, idle, context));
            initGl();
            source = new SurfaceTexture(textures[2]);
            source.setDefaultBufferSize(fit.captureWidth, fit.captureHeight);
            source.setOnFrameAvailableListener(texture -> {
                if (texture != source || pending) return;
                pending = true;
                wake.run();
            }, worker);
            capture = new Surface(source);
        } catch (RuntimeException failure) {
            close();
            throw failure;
        }
    }

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException("Projection surface unavailable");
    }

    private static int program(String fragment) {
        int id = glCreateProgram();
        AvcSurface.attach(id, GL_VERTEX_SHADER, "attribute vec2 p; varying highp vec2 uv;"
                + "void main(){gl_Position=vec4(p,0.,1.);uv=.5+p*vec2(.5,-.5);}");
        AvcSurface.attach(id, GL_FRAGMENT_SHADER, fragment);
        glBindAttribLocation(id, 0, "p");
        glLinkProgram(id);
        int[] status = new int[1];
        glGetProgramiv(id, GL_LINK_STATUS, status, 0);
        check(status[0] == GL_TRUE);
        return id;
    }

    private void initGl() {
        String header = "precision highp float; varying highp vec2 uv;";
        scale = program("#extension GL_OES_EGL_image_external : require\n" + header
                + "uniform samplerExternalOES image; uniform mat4 transform;"
                + "void main(){gl_FragColor=vec4(texture2D(image,(transform*vec4(uv,0.,1.)).xy).rgb,1.);}");
        transform = glGetUniformLocation(scale, "transform");
        compare = program(header + "uniform sampler2D a,b; void main(){"
                + "if(all(equal(texture2D(a,uv),texture2D(b,uv))))discard;gl_FragColor=vec4(1.);}");
        glUseProgram(compare);
        glUniform1i(glGetUniformLocation(compare, "b"), 1);
        blit = program(header + "uniform sampler2D image;void main(){gl_FragColor=texture2D(image,uv);}");
        glDisable(GL_DITHER);
        quad.put(new float[]{-1,-1, 1,-1, -1,1, 1,1}).rewind();
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(0, 2, GL_FLOAT, false, 0, quad);
        glGenQueries(1, result, 0);
        query = result[0];
        glGenTextures(3, textures, 0);
        glGenFramebuffers(2, targets, 0);
        for (int i = 0; i < 2; i++) {
            bind(GL_TEXTURE_2D, textures[i], GL_NEAREST);
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, W, H, 0, GL_RGBA, GL_UNSIGNED_BYTE, null);
            glBindFramebuffer(GL_FRAMEBUFFER, targets[i]);
            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, textures[i], 0);
            check(glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE);
        }
        bind(GL_TEXTURE_EXTERNAL_OES, textures[2], GL_LINEAR);
        check(glGetError() == GL_NO_ERROR);
    }

    private static void bind(int target, int texture, int filter) {
        glBindTexture(target, texture);
        glTexParameteri(target, GL_TEXTURE_MIN_FILTER, filter);
        glTexParameteri(target, GL_TEXTURE_MAG_FILTER, filter);
        glTexParameteri(target, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        glTexParameteri(target, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    }

    Surface surface() { return capture; }

    boolean changed() {
        if (!pending) return false;
        pending = false;
        source.updateTexImage();
        source.getTransformMatrix(matrix);
        int next = current == 0 ? 1 : 0;
        // Store row zero at the top for JPEG. The final blit flips it back for EGL.
        glBindFramebuffer(GL_FRAMEBUFFER, targets[next]);
        glClearColor(0, 0, 0, 1);
        glClear(GL_COLOR_BUFFER_BIT);
        glViewport(fit.left(), fit.top(), fit.width, fit.height);
        glUseProgram(scale);
        glUniformMatrix4fv(transform, 1, false, matrix, 0);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glViewport(0, 0, W, H);
        boolean changed = true;
        if (current >= 0) {
            // Compare every fitted pixel. Only a single query result crosses to the CPU.
            glUseProgram(compare);
            glActiveTexture(GL_TEXTURE1);
            glBindTexture(GL_TEXTURE_2D, textures[current]);
            glActiveTexture(GL_TEXTURE0);
            glBindTexture(GL_TEXTURE_2D, textures[next]);
            glColorMask(false, false, false, false);
            glBeginQuery(GL_ANY_SAMPLES_PASSED, query);
            glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
            glEndQuery(GL_ANY_SAMPLES_PASSED);
            glColorMask(true, true, true, true);
            glGetQueryObjectuiv(query, GL_QUERY_RESULT, result, 0);
            changed = result[0] != 0;
        }
        check(glGetError() == GL_NO_ERROR);
        current = next;
        return changed;
    }

    void attach(Surface input) {
        codec = input;
        window = eglCreateWindowSurface(display, config, input, new int[]{EGL_NONE}, 0);
        check(window != EGL_NO_SURFACE && eglMakeCurrent(display, window, window, context));
    }

    void submit(long nanos) {
        glUseProgram(blit);
        glBindTexture(GL_TEXTURE_2D, textures[current]);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        check(glGetError() == GL_NO_ERROR && EGLExt.eglPresentationTimeANDROID(display, window, nanos)
                && eglSwapBuffers(display, window));
    }

    void snapshot(Bitmap output) {
        if (still == null) still = ByteBuffer.allocateDirect(W * H * 4);
        still.clear();
        glBindFramebuffer(GL_FRAMEBUFFER, targets[current]);
        glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, still);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        check(glGetError() == GL_NO_ERROR);
        output.copyPixelsFromBuffer(still);
    }

    void detach() {
        if (window != EGL_NO_SURFACE) {
            eglMakeCurrent(display, idle, idle, context);
            eglDestroySurface(display, window);
            window = EGL_NO_SURFACE;
        }
        if (codec != null) codec.release();
        codec = null;
    }

    @Override public void close() {
        detach();
        if (capture != null) capture.release();
        if (source != null) {
            source.setOnFrameAvailableListener(null);
            source.release();
            source = null;
        }
        if (display != EGL_NO_DISPLAY) {
            eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
            if (idle != EGL_NO_SURFACE) eglDestroySurface(display, idle);
            if (context != EGL_NO_CONTEXT) eglDestroyContext(display, context);
            eglReleaseThread();
            eglTerminate(display);
        }
    }
}
