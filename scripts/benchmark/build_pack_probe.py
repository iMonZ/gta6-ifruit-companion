"""Compare packed camera delivery with an ordinary viewer on the same relay."""
import argparse
from pathlib import Path

import build_copy_probe
from build_camera_lock import replace


def prepare(dest):
    build_copy_probe.prepare(dest)
    replace(dest / 'build.sh', '--rename-manifest-package', '--debug-mode --rename-manifest-package')
    app = dest / 'src/com/gta6/ifruit'
    marker = '        super.onCreate(saved);'
    replace(app / 'MainActivity.java', marker, marker + '''
        MjpegStream.control = new java.io.File(getFilesDir(), "ordinary").exists();''')
    stream = app / 'MjpegStream.java'
    marker = '    static final class Jpeg {'
    replace(stream, marker, '''    static volatile boolean control;
''' + marker + '''
        int removed;''')
    replace(stream, 'endpoint.pinned() ? "X-iFruit-Camera-Pack:',
            '!control && endpoint.pinned() ? "X-iFruit-Camera-Pack:')
    replace(stream, '            packed = false;', '''            packed = false;
            removed = 0;''')
    replace(stream, '                unpack(input, length);', '''                int packedLength = length;
                unpack(input, length);
                removed = length - packedLength;''')
    queue = app / 'ClipQueue.java'
    marker = '    synchronized void reportTimeline() {'
    replace(queue, marker, '''    private long payload, removed;
    private int compact;
''' + marker + '''
        android.util.Log.i("IFRecord", "payload " + received + " " + payload + " " + compact + " " + removed);''')
    marker = '        int index = received++ * 3;'
    replace(queue, marker, marker + '''
        payload += frame.length;
        if (frame.removed > 0) {
            compact++;
            removed += frame.removed;
        }''')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path)
    prepare(parser.parse_args().dest)
