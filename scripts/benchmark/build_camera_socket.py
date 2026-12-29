"""Instrument a disposable pinned viewfinder. Never modify the shipping sources."""
import argparse
from pathlib import Path

from build_camera_lock import prepare as preview, replace


def prepare(dest):
    preview(dest)
    src = dest / 'src/com/gta6/ifruit'
    (src / 'SocketTrace.java').write_text(Path(__file__).with_name('socket_trace.java.in').read_text())
    replace(src / 'MainActivity.java', 'super.onCreate(saved);',
            'super.onCreate(saved);\n        SocketTrace.directory = getFilesDir();')
    stream = src / 'MjpegStream.java'
    replace(stream, 'private final InputStream input;',
            'private final InputStream input;\n        private SocketTrace trace;')
    replace(stream, 'InputStream in = new BufferedInputStream(connected.getInputStream(), 32768);',
            '''if (!endpoint.pinned()) throw new IOException("Use a paired camera");
        SocketTrace trace = new SocketTrace(raw, connected.getInputStream());
        InputStream in = new BufferedInputStream(trace, 32768);''')
    replace(stream, 'return new Reader(response.content(in)', 'Reader reader = new Reader(response.content(in)')
    replace(stream, 'equals(response.cameraPack));',
            '''equals(response.cameraPack));
        reader.trace = trace;
        return reader;''')
    replace(stream, '                    next.read(input, packing);',
            '''                    long startUs = SocketTrace.now();
                    next.read(input, packing);
                    trace.frame(startUs, next.publishedUs());''')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    prepare(parser.parse_args().folder)
