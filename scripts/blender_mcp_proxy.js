#!/usr/bin/env node
/*
 * Blender MCP Antigravity Bridge
 * ------------------------------
 * Speaks MCP JSON-RPC 2.0 over a Unix-domain socket / Windows named pipe
 * named `datacloud-mcp-<id>` (matching Antigravity's mcp_proxy_bundle.js
 * convention), and forwards every request to the Blender add-on's HTTP
 * MCP endpoint at http://127.0.0.1:8765/mcp by default.
 *
 * Wire format (MCP stdio):
 *   - newline-delimited JSON-RPC 2.0 messages (one message per line)
 *   - notifications (no `id`) receive no reply
 *   - requests (have `id`) receive one JSON-RPC response line back
 *   - batches (top-level JSON array) are forwarded as one HTTP body
 *
 * Config (env vars):
 *   BLENDER_MCP_SERVER_ID  pipe/socket id (default: blender)
 *   BLENDER_MCP_URL        upstream HTTP endpoint (default: http://127.0.0.1:8765/mcp)
 *   BLENDER_MCP_TOKEN      optional Bearer token (matches add-on `auth_token` pref)
 *   BLENDER_MCP_HTTP_TIMEOUT_MS  per-request HTTP timeout (default: 30000)
 *   BLENDER_MCP_MAX_LINE_BYTES   cap on incoming line size (default: 8 MiB)
 *
 * Usage:
 *   node blender_mcp_proxy.js                # listen in foreground
 *   node blender_mcp_proxy.js --check        # probe upstream then exit 0/1
 *   node blender_mcp_proxy.js --help
 */

'use strict';

const http = require('http');
const https = require('https');
const net = require('net');
const os = require('os');
const path = require('path');
const fs = require('fs');

const SERVER_ID = (process.env.BLENDER_MCP_SERVER_ID || 'blender').replace(/[^a-zA-Z0-9_-]/g, '');
const URL_RAW = process.env.BLENDER_MCP_URL || 'http://127.0.0.1:8765/mcp';
const TOKEN = process.env.BLENDER_MCP_TOKEN || '';
const HTTP_TIMEOUT_MS = Number(process.env.BLENDER_MCP_HTTP_TIMEOUT_MS || 30000);
const MAX_LINE_BYTES = Number(process.env.BLENDER_MCP_MAX_LINE_BYTES || 8 * 1024 * 1024);

if (!SERVER_ID) {
  console.error('[blender-mcp-proxy] Invalid BLENDER_MCP_SERVER_ID (empty after sanitization).');
  process.exit(2);
}

function getSocketPath(id) {
  if (process.platform === 'win32') {
    return `\\\\.\\pipe\\datacloud-mcp-${id}`;
  }
  return path.join(os.tmpdir(), `datacloud-mcp-${id}.sock`);
}

function parseUrl(u) {
  const parsed = new URL(u);
  return {
    protocol: parsed.protocol,
    hostname: parsed.hostname,
    port: parsed.port || (parsed.protocol === 'https:' ? '443' : '80'),
    path: (parsed.pathname || '/') + (parsed.search || ''),
  };
}

const target = parseUrl(URL_RAW);
const httpLib = target.protocol === 'https:' ? https : http;
const httpAgent = new httpLib.Agent({ keepAlive: true, maxSockets: 16 });

/**
 * Forward a single JSON-RPC body to the upstream Blender add-on.
 * Returns the raw response body (string) or throws on transport error.
 */
function forwardRequest(body) {
  return new Promise((resolve, reject) => {
    const req = httpLib.request(
      {
        hostname: target.hostname,
        port: target.port,
        path: target.path,
        method: 'POST',
        agent: httpAgent,
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json, text/event-stream',
          'Content-Length': Buffer.byteLength(body),
        },
      },
      (res) => {
        const chunks = [];
        res.on('data', (c) => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          if (res.statusCode === 200 || res.statusCode === 202) {
            resolve(text);
          } else if (res.statusCode === 204) {
            resolve(''); // notification accepted with no body
          } else {
            reject(new Error(`HTTP ${res.statusCode}: ${text.slice(0, 500)}`));
          }
        });
      }
    );
    req.on('error', reject);
    req.setTimeout(HTTP_TIMEOUT_MS, () => {
      req.destroy(new Error(`Upstream timeout after ${HTTP_TIMEOUT_MS}ms`));
    });
    if (TOKEN) req.setHeader('Authorization', `Bearer ${TOKEN}`);
    req.write(body);
    req.end();
  });
}

/**
 * Build a JSON-RPC error response. `id` may be null if the request was
 * unparseable.
 */
function rpcError(id, code, message) {
  return JSON.stringify({ jsonrpc: '2.0', id: id ?? null, error: { code, message } });
}

function handleLine(line, socket) {
  const trimmed = line.trim();
  if (!trimmed) return; // ignore blank keepalive lines

  if (Buffer.byteLength(trimmed) > MAX_LINE_BYTES) {
    socket.write(rpcError(null, -32600, `Line exceeds ${MAX_LINE_BYTES} bytes`) + '\n');
    return;
  }

  // Detect a notification (no `id` field) so we don't write a reply.
  let isNotification = false;
  try {
    const parsed = JSON.parse(trimmed);
    if (Array.isArray(parsed)) {
      isNotification = parsed.every((m) => m && typeof m === 'object' && !('id' in m));
    } else if (parsed && typeof parsed === 'object') {
      isNotification = !('id' in parsed);
    }
  } catch {
    // Unparseable; we'll let forwardRequest surface the upstream error
    // or fall through to a parse error here.
  }

  forwardRequest(trimmed)
    .then((responseBody) => {
      if (isNotification || !responseBody) return; // no reply for notifications
      socket.write(responseBody);
      if (!responseBody.endsWith('\n')) socket.write('\n');
    })
    .catch((err) => {
      const message = err && err.message ? err.message : String(err);
      socket.write(rpcError(null, -32603, `Upstream Blender MCP error: ${message}`) + '\n');
    });
}

function attachConnection(socket) {
  let buf = Buffer.alloc(0);
  socket.on('data', (chunk) => {
    buf = Buffer.concat([buf, chunk]);
    let idx;
    while ((idx = buf.indexOf(0x0a)) !== -1) {
      const line = buf.subarray(0, idx).toString('utf8');
      buf = buf.subarray(idx + 1);
      try {
        handleLine(line, socket);
      } catch (err) {
        // Defensive: a synchronous throw inside handleLine shouldn't kill
        // the connection.
        const msg = err && err.message ? err.message : String(err);
        socket.write(rpcError(null, -32603, `Bridge error: ${msg}`) + '\n');
      }
    }
    if (buf.length > MAX_LINE_BYTES * 2) {
      // Pathological client: no newline seen in a huge buffer. Reset.
      buf = Buffer.alloc(0);
      socket.write(rpcError(null, -32600, 'Framing error: no newline in buffer') + '\n');
    }
  });
  socket.on('error', () => {});
  socket.on('close', () => { buf = Buffer.alloc(0); });
}

function start() {
  const socketPath = getSocketPath(SERVER_ID);

  // On Unix, an old socket file can prevent rebinding. Best-effort cleanup.
  if (process.platform !== 'win32') {
    try { fs.unlinkSync(socketPath); } catch (_) { /* ignore */ }
  }

  const server = net.createServer((sock) => attachConnection(sock));

  server.on('error', (err) => {
    console.error(`[blender-mcp-proxy] listen error on ${socketPath}: ${err.message}`);
    process.exit(1);
  });

  server.listen(socketPath, () => {
    process.stderr.write(`[blender-mcp-proxy] listening on ${socketPath}\n`);
    process.stderr.write(`[blender-mcp-proxy] forwarding to ${URL_RAW}${TOKEN ? ' (with bearer token)' : ''}\n`);
  });

  const shutdown = (sig) => {
    process.stderr.write(`[blender-mcp-proxy] received ${sig}, shutting down\n`);
    server.close(() => {
      if (process.platform !== 'win32') {
        try { fs.unlinkSync(socketPath); } catch (_) { /* ignore */ }
      }
      process.exit(0);
    });
    setTimeout(() => process.exit(0), 2000).unref();
  };
  process.on('SIGTERM', () => shutdown('SIGTERM'));
  process.on('SIGINT', () => shutdown('SIGINT'));
}

async function checkUpstream() {
  // Use a bare `initialize` handshake to verify the upstream is reachable.
  const probe = JSON.stringify({
    jsonrpc: '2.0',
    id: 'probe',
    method: 'initialize',
    params: {
      protocolVersion: '2024-11-05',
      capabilities: {},
      clientInfo: { name: 'blender-mcp-proxy-check', version: '0.0.0' },
    },
  });
  try {
    const body = await forwardRequest(probe);
    process.stdout.write(`[blender-mcp-proxy] upstream OK at ${URL_RAW}\n${body}\n`);
    process.exit(0);
  } catch (err) {
    process.stderr.write(`[blender-mcp-proxy] upstream FAILED at ${URL_RAW}: ${err.message}\n`);
    process.exit(1);
  }
}

function usage() {
  process.stdout.write(
    [
      'blender_mcp_proxy.js - Antigravity <-> Blender MCP bridge',
      '',
      'Usage:',
      '  node blender_mcp_proxy.js            listen on the named pipe / socket',
      '  node blender_mcp_proxy.js --check    probe the upstream and exit',
      '  node blender_mcp_proxy.js --help     show this help',
      '',
      'Environment:',
      '  BLENDER_MCP_SERVER_ID      pipe/socket id (default: blender)',
      '  BLENDER_MCP_URL            upstream URL (default: http://127.0.0.1:8765/mcp)',
      '  BLENDER_MCP_TOKEN          optional Bearer token',
      '  BLENDER_MCP_HTTP_TIMEOUT_MS  per-request timeout in ms (default: 30000)',
      '',
      `Default socket path: ${getSocketPath(SERVER_ID)}`,
      '',
    ].join('\n')
  );
}

if (process.argv.includes('--help') || process.argv.includes('-h')) {
  usage();
  process.exit(0);
}
if (process.argv.includes('--check')) {
  checkUpstream();
} else {
  start();
}
