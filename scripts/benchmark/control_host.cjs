// SPDX-License-Identifier: GPL-3.0-or-later
// Local game control, Node 22+. Supply the disposable profile's pairing JSON on stdin.
// Test only on foot, on the stock home grid with the phone closed. Does not take photos.
const fs = require('node:fs');
const os = require('node:os');
const {setTimeout: sleep} = require('node:timers/promises');
const [flag, address, count, option, value, check, file, repeat, gap] = process.argv.slice(2);
const sweep = option === '--after-ready-ms';
const delay = sweep && /^\d+$/.test(value) ? Number(value) : sweep ? NaN : 1300;
const doubleExit = repeat === '--repeat-exit-ms' && /^\d+$/.test(gap) && Number(gap) <= 150;
const hasHome = check === '--home-jpeg' && !!file;
const validArgs = process.argv.length === 7 ||
    (hasHome && (process.argv.length === 9 || (process.argv.length === 11 && doubleExit)));
if (option !== undefined && (!sweep || !Number.isInteger(delay) || delay < 0 || delay > 2000 || !validArgs)) {
    throw Error('Expected --after-ready-ms 0..2000 [--home-jpeg FILE [--repeat-exit-ms 0..150]]');
}
const compare = file ? require('./home_grid.cjs').homeCheck(file) : null;
const n = Number(count);
if (flag !== '--disposable' || !Number.isInteger(n) || n < 1 || n > 30 ||
    !/^\d+\.\d+\.\d+\.\d+:\d+$/.test(address) ||
    !Object.values(os.networkInterfaces()).flat().some(a => a.address === address.split(':')[0])) {
    throw Error('Expected --disposable LOCAL_IPV4:PORT PAIRS');
}
const now = () => Number(process.hrtime.bigint() / 1000n);
let socket, status, pending, picture, wake, latest;
let phase = "connect";
const stopVideo = new AbortController();
async function observe(token, pin) {
    const res = await fetch('http://' + address + '/stream', {
        headers: {'X-iFruit-Token':token, 'X-iFruit-Pin':pin, 'X-iFruit-Camera-Timing':'1'},
        signal:stopVideo.signal, redirect:'error'
    });
    if (!res.ok) throw Error('Stream unavailable');
    let buffer = Buffer.alloc(0);
    for await (const chunk of res.body) {
        buffer = Buffer.concat([buffer, chunk]);
        if (buffer.length > 5*1024*1024) throw Error('Oversized part');
        for (;;) {
            const split = buffer.indexOf('\r\n\r\n');
            if (split < 0) break;
            const header = buffer.toString('ascii', 0, split);
            const size = Number(header.match(/content-length: (\d+)/i)?.[1]);
            if (!Number.isInteger(size) || size < 21 || size > 4*1024*1024) throw Error('Bad size');
            const end = split+4+size;
            if (buffer.length < end+2) break;
            const at = now();
            const jpg = buffer.subarray(split+4,end);
            buffer = buffer.subarray(end+2);
            const id = jpg.toString('ascii',12,20);
            if (jpg.readUInt32BE() !== 0xffd8ffef || jpg.toString('ascii',6,12) !== 'IFRT1:' ||
                !/^[A-F0-9]{8}$/.test(id) || jpg.readUInt16BE(size-2) !== 0xffd9) throw Error('Bad picture');
            const route = parseInt(id,16);
            if (compare) latest = {route, jpeg:Buffer.from(jpg)};
            if (route !== picture?.route) picture = {route, at, timed:jpg.toString('ascii',24,30)==='IFTS1:'};
        }
    }
}
function send(cmd) {
    socket.send(JSON.stringify(cmd));
}
async function waitFor(predicate) {
    const stop = now() + 6000000;
    while (!predicate()) {
        if (now() > stop) throw Error('Missing game response');
        await sleep(10);
    }
}
function ready(mode) {
    return status?.game_hooked && status.viewer && status.frame_routes && status.scoped_input &&
        status.mode === mode && !status.stowing && !status.android_tile && status.route_id > 0;
}
// Read the game counter independently. WebSocket status may only update
// on a mode change, before the final input dispatch in the old build.
async function backCount(headers) {
    const res = await fetch('http://' + address + '/api/status', {
        headers, redirect:'error', signal:AbortSignal.timeout(2000)
    });
    if (!res.ok) throw Error('Status unavailable');
    const value = (await res.json()).back_presses;
    if (!Number.isSafeInteger(value) || value < 0) throw Error('Missing Back counter');
    return value;
}
async function measure(action, headers) {
    phase = action;
    const open = action === 'open';
    if (!ready(open ? 'phone' : 'camera') || status.view_only) throw Error('Unexpected start screen');
    const route = status.route_id;
    const before = !open && doubleExit ? await backCount(headers) : undefined;
    if (before !== undefined && (!ready('camera') || status.route_id !== route ||
        picture?.route !== route || status.view_only)) throw Error('Camera changed');
    let difference, checkUs;
    if (open && compare) {
        phase = 'home check';
        const start = now();
        if (latest?.route !== route) throw Error('Missing home picture');
        difference = compare(latest.jpeg);
        checkUs = now() - start;
        if (!(difference < 0.075) || checkUs > 100000) {
            console.error(JSON.stringify({skipped:true,route,difference,checkUs,
                opened:wake.start,first:picture.at,waitAt:wake.waiting,readyAt:wake.ready}));
            throw Error('Unconfirmed home screen');
        }
        phase = action;
    }
    pending = {action, before: route, start: now()};
    if (open && sweep) {
        if (picture?.route !== route || !status.touch || wake.route !== route ||
            !wake.ready || picture.at < wake.start) throw Error('Phone changed before input');
        // Keep a record even if the game never opens Camera. No automatic retry.
        console.error(JSON.stringify({opened:wake.start, first:picture.at, route, at:pending.start,
                                      waitAt:wake.waiting, readyAt:wake.ready, difference, checkUs}));
    }
    if (open) {
        for (const down of [1, 0]) send({t:'touch', x:0.19, y:0.477, down, route_id:route});
    } else {
        const exit = {t:'camera', action:'exit', route_id:route};
        send(exit);
        if (doubleExit) {
            if (Number(gap)) await sleep(Number(gap));
            pending.repeatMs = Number(gap);
            // Never retarget a delayed repeat to a new page.
            if (ready('camera') && !status.view_only && status.route_id === route && picture?.route === route) {
                pending.repeatUs = now() - pending.start;
                send(exit);
            }
        }
    }
    await waitFor(() => pending.after !== undefined && picture?.route === pending.after);
    if (picture.at < pending.start || picture.timed !== open) throw Error('Wrong picture');
    pending.jpeg = picture.at;
    pending.timed = picture.timed;
    if (before !== undefined) {
        await sleep(600);
        pending.backs = await backCount(headers) - before;
    }
    console.log(JSON.stringify(pending));
    pending = null;
}
async function main() {
    const {token, pin} = JSON.parse(fs.readFileSync(0, 'utf8'));
    if (!token || !pin) throw Error('Missing credentials');
    const query = new URLSearchParams({t:token, pin});
    observe(token, pin).catch(() => {
        if (!stopVideo.signal.aborted) { console.error('Video failed'); process.exit(1); }
    });
    socket = new WebSocket('ws://' + address + '/api/ws?' + query);
    socket.onerror = () => { console.error('WebSocket failed'); process.exit(1); };
    socket.onmessage = event => {
        const at = now();
        const s = JSON.parse(event.data);
        if (typeof s.phone_visible !== 'boolean') return;
        if (wake && s.mode === 'phone') {
            if (s.native_waiting && s.view_only && !s.touch && !wake.waiting) wake.waiting = at;
            if (s.touch && !s.native_waiting && !s.view_only && !wake.ready) {
                wake.ready = at;
                wake.route = s.route_id;
            }
        }
        status = s;
        if (pending && !pending.after && s.route_id !== pending.before &&
            s.camera === (pending.action === 'open')) {
            pending.after = s.route_id;
            pending.status = at;
        }
    };
    await waitFor(() => ready('hidden'));
    for (let i = 0; i < n; i++) {
        phase = "standby";
        await waitFor(() => ready('hidden'));
        phase = "wake";
        if (sweep) wake = {start:now(), waiting:0, ready:0};
        send({t:'unlock'});
        await waitFor(() => ready('phone') && status.touch && picture?.route === status.route_id);
        if (delay) await sleep(delay);
        await measure('open');
        wake = undefined;
        await sleep(1300);
        await measure('exit', {'X-iFruit-Token':token, 'X-iFruit-Pin':pin});
        await sleep(2600);
        if (ready('phone')) send({t:'lock'});
    }
    stopVideo.abort();
    socket.close();
}
main().catch(() => {
    console.error('Stopped during', phase, 'with game route', status?.route_id, 'and picture', picture?.route);
    process.exit(1);
});
