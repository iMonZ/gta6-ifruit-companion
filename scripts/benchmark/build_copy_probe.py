"""Cut one PC-copy body on a test handset without modifying either game or relay."""
import argparse
from pathlib import Path

import build_record_probe
from build_camera_lock import replace


def prepare(dest):
    build_record_probe.prepare(dest)
    source = dest / 'src/com/gta6/ifruit/SourceCopy.java'
    # Only the preview owns this connection. Read half a JPEG, close the stream,
    # then let the production read and reconnect handle the resulting exception.
    marker = '            input.readFully(jpeg.bytes, 0, length);'
    replace(source, marker, '''
            if (retry != null && complete >= remaining) {
                input.readFully(jpeg.bytes, 0, length / 2);
                android.util.Log.i("IFCopy", "cut " + complete + " " + remaining + " " + length);
                input.close();
            }
''' + marker)
    marker = '                if (input.readInt() != remaining) throw new IOException("Wrong PC copy length");'
    replace(source, marker, marker + '''
                android.util.Log.i("IFCopy", "resume " + complete + " " + remaining);''')
    # Keep timing only. Emit on completion, away from the live recording path.
    marker = '        private int complete;'
    replace(source, marker, marker + '''
        private final long[] stamps = new long[1810];''')
    marker = '            complete++;'
    replace(source, marker, '            stamps[complete] = time;\n' + marker + '''
            if (remaining == 0) {
                for (int i = 0; i < complete; i += 32) {
                    StringBuilder line = new StringBuilder("copy ").append(i);
                    for (int j = i; j < Math.min(complete, i + 32); j++)
                        line.append(' ').append(stamps[j]);
                    android.util.Log.i("IFCopy", line.toString());
                }
            }''')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path)
    prepare(parser.parse_args().dest)
