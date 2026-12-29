// SPDX-License-Identifier: GPL-3.0-or-later
// Local benchmark only. A portrait route can contain an open conversation.
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');

function grid(jpeg) {
    if (!jpeg || jpeg.length > 4*1024*1024 || jpeg.length < 4 ||
        jpeg.readUInt16BE() !== 0xffd8 || jpeg.readUInt16BE(jpeg.length-2) !== 0xffd9)
        throw Error('Invalid home JPEG');
    // Only compare the two central icon rows. Exclude clocks and notifications.
    const pixels = execFileSync('magick', ['-limit','area','1MP','-limit','disk','0',
        'jpeg:-','-crop','404x230+50+440','+repage','-depth','8','rgb:-'],
        {input:jpeg, timeout:1500, stdio:['pipe','pipe','pipe']});
    if (pixels.length !== 404*230*3) throw Error('Unexpected home grid size');
    return pixels;
}

function homeCheck(file) {
    const info = fs.statSync(file);
    if (!info.isFile() || info.size > 4*1024*1024)
        throw Error('Expected a local home JPEG');
    const reference = grid(fs.readFileSync(file));
    return jpeg => {
        const current = grid(jpeg);
        let sum = 0;
        for (let i = 0; i < current.length; i++) sum += Math.abs(current[i]-reference[i]);
        return sum / (255 * current.length);
    };
}

module.exports = {homeCheck};
