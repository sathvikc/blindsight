// Call the published comparator on the same decoded samples as Python.
import {readFileSync, writeFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {performance} from "node:perf_hooks";

const [modulePath, width, height] = process.argv.slice(2);
const {default: match} = await import(pathToFileURL(modulePath));
const size = width * height;
const input = readFileSync(0);
const query = input.subarray(0, 4 * size);
const reference = input.subarray(4 * size);
for (const threshold of [0.1, 0.03, 0.015]) {
    const diff = Buffer.alloc(size * 4);
    const start = performance.now();
    const before = process.cpuUsage();
    const count = match(query, reference, diff, +width, +height, {threshold, diffMask: true});
    const {user, system} = process.cpuUsage(before);
    console.error(JSON.stringify({threshold, count, cpu: (user + system) / 1e6,
        wall: (performance.now() - start) / 1000, rssKiB: process.resourceUsage().maxRSS}));
    const mask = Buffer.alloc(size);
    for (let i = 0; i < size; i++) mask[i] = diff[4 * i + 3] !== 0 ? 1 : 0;
    writeFileSync(1, mask);
}
