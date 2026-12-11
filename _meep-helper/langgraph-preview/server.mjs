import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { ask } from './graph.mjs';
import { questionLimit } from '../answer.mjs';

const host = '127.0.0.1';
const port = Number(process.env.MEEP_HELPER_PORT ?? '8795');
const hostHeader = `${host}:${port}`;
const staticFiles = new Map([
  ['/', ['index.html', 'text/html']],
  ['/widget.css', ['widget.css', 'text/css']],
  ['/widget.mjs', ['widget.mjs', 'text/javascript']],
]);

function sendJson(response, status, payload) {
  response.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  response.end(JSON.stringify(payload));
}

async function handleChat(request, response) {
  if (request.method !== 'POST') {
    response.setHeader('Allow', 'POST');
    return sendJson(response, 405, { error: 'Use POST for chat requests.' });
  }
  if (!/^application\/json(?:\s*;|$)/i.test(request.headers['content-type'] ?? '')) {
    return sendJson(response, 415, { error: 'Send JSON with Content-Type: application/json.' });
  }
  const parts = [];
  let size = 0;
  for await (const part of request.iterator({ destroyOnReturn: false })) {
    size += part.length;
    if (size > 8192) {
      request.resume();
      return sendJson(response, 413, { error: 'The request is too large.' });
    }
    parts.push(part);
  }
  let input;
  try {
    input = JSON.parse(Buffer.concat(parts).toString('utf8'));
  } catch {
    return sendJson(response, 400, { error: 'Invalid JSON.' });
  }
  if (typeof input?.question !== 'string' || !input.question.trim() || input.question.length > questionLimit) {
    return sendJson(response, 400, { error: `Enter a question of 1 to ${questionLimit} characters.` });
  }
  return sendJson(response, 200, await ask(input));
}

const server = createServer(async (request, response) => {
  response.setHeader('Cache-Control', 'no-store');
  response.setHeader('X-Content-Type-Options', 'nosniff');
  try {
    if (request.headers.host !== hostHeader ||
      (request.headers.origin && request.headers.origin !== `http://${hostHeader}`)) {
      return sendJson(response, 403, { error: 'Open the preview using its local address.' });
    }
    const path = new URL(request.url, `http://${hostHeader}`).pathname;
    if (path === '/api/chat') return await handleChat(request, response);
    const file = staticFiles.get(path);
    if (!file || request.method !== 'GET') return sendJson(response, 404, { error: 'Not found.' });
    const [name, type] = file;
    const content = await readFile(new URL(`./ui/${name}`, import.meta.url));
    response.writeHead(200, { 'Content-Type': `${type}; charset=utf-8` });
    response.end(content);
  } catch (error) {
    console.error(error);
    if (!response.headersSent) sendJson(response, 500, { error: 'Meep Helper could not finish the request.' });
  }
});

if (!Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error('MEEP_HELPER_PORT must be an integer from 1024 to 65535.');
}
server.listen(port, host, () => console.log(`Meep Helper preview: http://${hostHeader}/`));
