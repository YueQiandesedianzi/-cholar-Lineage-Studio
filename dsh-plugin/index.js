import { startAnalysis } from './analysis.js';

export const inject = { required: ['webServer'], optional: ['llm'] };

const defaultPort = 5000;
const port = Number(process.env.REVIEWGIT_DSH_PORT ?? defaultPort);
const origin = `http://127.0.0.1:${port}`;
const launchCommand = `python scripts/launch.py${port === defaultPort ? '' : ` --port ${port}`}`;

async function statusResource(request) {
  const headers = { 'Cache-Control': 'no-store' };
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    return Response.json({ status: 'invalidPort' }, { headers });
  }
  let status = 'unexpected';
  try {
    const response = await fetch(`${origin}/api/ready`, {
      cache: 'no-store',
      redirect: 'manual',
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(1800)]),
    });
    if (response.ok && response.headers.get('content-type')?.includes('application/json')) {
      const health = await response.json().catch(() => null);
      if (health?.service === 'reviewgit' && health.status === 'ready') {
        return Response.json({ status: 'ready', overviewUrl: `${origin}/` }, { headers });
      }
    }
  } catch {
    status = 'unreachable';
  }
  return Response.json({ status, launchCommand }, { headers });
}

export function apply(ctx) {
  if (ctx.llm) startAnalysis(ctx);
  ctx.effect(() => ctx.webServer.register({
    kind: 'exact',
    path: '/reviewgit-workbench/status',
    resource: statusResource,
  }));
}
