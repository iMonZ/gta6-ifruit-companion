package com.gta6.ifruit;

import android.graphics.Bitmap;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLExt;
import android.opengl.EGLSurface;
import android.opengl.GLUtils;
import android.view.Surface;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

import static android.opengl.EGL14.*;
import static android.opengl.GLES20.*;

/** Draw the fitted RGBA bitmap into MediaCodec without a Java RGB-to-YUV loop.
 * The share worker owns this EGL context and all its resources. */
final class AvcSurface implements AutoCloseable {
    private static final int EGL_RECORDABLE_ANDROID = 0x3142;
    private final Surface input;
    private EGLDisplay display = EGL_NO_DISPLAY;
    private EGLContext context = EGL_NO_CONTEXT;
    private EGLSurface window = EGL_NO_SURFACE;
    private final FloatBuffer quad = ByteBuffer.allocateDirect(8 * Float.BYTES)
            .order(ByteOrder.nativeOrder()).asFloatBuffer();

    AvcSurface(Surface input) {
        this(input, ShareFrames.WIDTH, ShareFrames.HEIGHT);
    }

    AvcSurface(Surface input, int width, int height) {
        this.input = input;
        try {
            display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
            check(display != EGL_NO_DISPLAY && eglInitialize(display, null, 0, null, 0));
            EGLConfig[] configs = new EGLConfig[1];
            int[] count = new int[1];
            int[] attributes = {
                EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8,
                EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
                EGL_RECORDABLE_ANDROID, EGL_TRUE, EGL_NONE
            };
            check(eglChooseConfig(display, attributes, 0, configs, 0, 1, count, 0) && count[0] > 0);
            context = eglCreateContext(display, configs[0], EGL_NO_CONTEXT,
                    new int[]{EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE}, 0);
            check(context != EGL_NO_CONTEXT);
            window = eglCreateWindowSurface(display, configs[0], input, new int[]{EGL_NONE}, 0);
            check(window != EGL_NO_SURFACE && eglMakeCurrent(display, window, window, context));
            initGl(width, height);
        } catch (RuntimeException failure) {
            close();
            throw failure;
        }
    }

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException("AVC input surface unavailable");
    }

    static void attach(int program, int type, String source) {
        int shader = glCreateShader(type);
        glShaderSource(shader, source);
        glCompileShader(shader);
        glAttachShader(program, shader);
        glDeleteShader(shader);
    }

    private void initGl(int width, int height) {
        int program = glCreateProgram();
        attach(program, GL_VERTEX_SHADER, "attribute vec2 p; varying vec2 uv; void main(){"
                + "gl_Position=vec4(p,0.,1.); uv=vec2(.5)+p*vec2(.5,-.5);}");
        attach(program, GL_FRAGMENT_SHADER, "precision mediump float; varying vec2 uv;"
                + "uniform sampler2D image; void main(){gl_FragColor=texture2D(image,uv);}");
        glBindAttribLocation(program, 0, "p");
        glLinkProgram(program);
        int[] result = new int[1];
        glGetProgramiv(program, GL_LINK_STATUS, result, 0);
        check(result[0] == GL_TRUE);
        glUseProgram(program);
        quad.put(new float[]{-1,-1, 1,-1, -1,1, 1,1}).rewind();
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(0, 2, GL_FLOAT, false, 0, quad);
        glGenTextures(1, result, 0);
        glBindTexture(GL_TEXTURE_2D, result[0]);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, width, height,
                0, GL_RGBA, GL_UNSIGNED_BYTE, null);
        glViewport(0, 0, width, height);
        check(glGetError() == GL_NO_ERROR);
    }

    void submit(Bitmap frame, long nanos) {
        GLUtils.texSubImage2D(GL_TEXTURE_2D, 0, 0, 0, frame);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        check(glGetError() == GL_NO_ERROR && EGLExt.eglPresentationTimeANDROID(display, window, nanos)
                && eglSwapBuffers(display, window));
    }

    @Override public void close() {
        if (display != EGL_NO_DISPLAY) {
            eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
            if (window != EGL_NO_SURFACE) eglDestroySurface(display, window);
            // Destroying this unshared context also frees its GL program and texture.
            if (context != EGL_NO_CONTEXT) eglDestroyContext(display, context);
            eglReleaseThread();
            eglTerminate(display);
        }
        input.release();
    }
}
