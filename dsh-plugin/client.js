window.__ModuleLoader__.load({
  id: '@local/reviewgit-workbench',
  factory(require) {
    const { createElement: h, useRef, useState } = require('react');
    const browserStore = 'dsh.sidebar-browser.v1';
    const statuses = {
      unreachable: ['ReviewGit 服务未运行或无法连接', '在 ReviewGit 仓库根目录运行下面的命令，保持终端打开，再回来重试。'],
      unexpected: ['设定的端口未返回 ReviewGit 状态', '请先检查占用端口的程序，再从 ReviewGit 仓库根目录启动服务。'],
      invalidPort: ['ReviewGit 端口设置无效', '请将 REVIEWGIT_DSH_PORT 设为 1 到 65535 之间的整数，再重启 DSH。'],
      checkFailed: ['暂时无法检查 ReviewGit', '请重新检查。如果提示持续出现，请重启 DSH 后再试。'],
      noSession: ['请先打开一个 DSH 会话', '进入会话后，再点击「打开 ReviewGit」。'],
      tabFailed: ['暂时无法切换到 ReviewGit 标签', '请回到 DSH 会话后再试。'],
    };

    function isProjectAddress(value, overview) {
      try {
        const url = new URL(value);
        return url.protocol === overview.protocol && ['127.0.0.1', 'localhost'].includes(url.hostname)
          && url.port === overview.port && url.pathname === overview.pathname && !url.username && !url.password;
      } catch {
        return false;
      }
    }

    function savedBrowserTabs(sessionId) {
      // DSH Browser saves its latest address per tab and per session.
      try {
        return JSON.parse(localStorage.getItem(`${browserStore}.${sessionId}`))?.byTab ?? {};
      } catch {
        return {};
      }
    }

    function waitForSession(mounted, sessionId) {
      if (mounted.getSnapshot() === sessionId) return Promise.resolve(true);
      return new Promise(resolve => {
        const unsubscribe = mounted.subscribe(() => {
          if (mounted.getSnapshot() === sessionId) finish(true);
        });
        const timer = setTimeout(() => finish(false), 2500);
        function finish(found) {
          clearTimeout(timer);
          unsubscribe();
          resolve(found);
        }
      });
    }

    return {
      inject: ['slots', 'sidebarRight', 'uiWorkspace', 'locale'],
      apply(ctx) {
        const sidebar = ctx.sidebarRight;
        const browserText = ctx.locale.bind('sidebarBrowser');
        // Track newly created tabs until Browser writes their first address checkpoint.
        const opening = new Map();
        let lastProjectTab;

        function findProjectTab(current, overview) {
          const browserTabs = sidebar.openTabs.getSnapshot().filter(tab => tab.kind === 'browser');
          const bySession = new Map();
          const matches = browserTabs.filter(({ sessionId, tabId }) => {
            if (!bySession.has(sessionId)) bySession.set(sessionId, savedBrowserTabs(sessionId));
            const state = bySession.get(sessionId)[tabId];
            if (state) {
              if (opening.get(sessionId) === tabId) opening.delete(sessionId);
              return isProjectAddress(state.entries?.[state.index]?.url, overview);
            }
            return opening.get(sessionId) === tabId;
          });
          return matches.find(tab => tab.sessionId === current && tab.tabId === sidebar.active()?.id)
            ?? matches.find(tab => tab.sessionId === current)
            ?? matches.find(tab => tab.sessionId === lastProjectTab?.sessionId && tab.tabId === lastProjectTab.tabId)
            ?? matches[0];
        }

        async function openProject(overviewUrl) {
          const overview = new URL(overviewUrl);
          const current = sidebar.mounted.getSnapshot();
          const existing = findProjectTab(current, overview);
          if (existing) {
            const { sessionId, tabId } = existing;
            if (current !== sessionId) ctx.uiWorkspace.openSession(sessionId);
            if (!await waitForSession(sidebar.mounted, sessionId)) return 'tabFailed';
            if (!sidebar.isExpanded()) sidebar.toggleExpanded();
            sidebar.focus(tabId);
            lastProjectTab = existing;
            // DSH keeps a healthy tab as-is. Restore failed or suspended Browser content in that tab.
            requestAnimationFrame(() => {
              requestAnimationFrame(() => {
                if (sidebar.mounted.getSnapshot() !== sessionId || sidebar.active()?.id !== tabId) return;
                const elements = document.querySelectorAll(`[data-sidebar-right-tab="${CSS.escape(tabId)}"]`);
                for (const element of elements) {
                  const restore = [...element.querySelectorAll('section[aria-label]')]
                    .find(section => section.getAttribute('aria-label') === browserText('restore.previous'));
                  const failure = [...element.querySelectorAll('[role="status"]')]
                    .find(node => node.textContent.trim() !== browserText('sandbox.warning'));
                  const target = (restore || failure) && sidebar.focusedTarget(element);
                  if (target?.tabId === tabId) target.occurrence?.commands.refresh?.();
                }
              });
            });
            return null;
          }
          if (!current) return 'noSession';
          const before = sidebar.active()?.id;
          sidebar.openTab('browser', { params: { url: overviewUrl } });
          const active = sidebar.active();
          if (active?.kind === 'browser' && active.id !== before) {
            opening.set(current, active.id);
            lastProjectTab = { sessionId: current, tabId: active.id };
          }
          return null;
        }

        function ReviewGitEntry() {
          const [state, setState] = useState(null);
          const busy = useRef(false);

          async function checkAndOpen() {
            if (busy.current) return;
            busy.current = true;
            setState({ status: 'checking' });
            try {
              const response = await fetch('reviewgit-workbench/status', {
                cache: 'no-store', signal: AbortSignal.timeout(3500),
              });
              if (!response.ok) throw new Error('Status request failed');
              const result = await response.json();
              if (['unreachable', 'unexpected', 'invalidPort'].includes(result.status)) {
                setState(result);
              } else if (result.status === 'ready') {
                try {
                  const error = await openProject(result.overviewUrl);
                  setState(error ? { status: error } : null);
                } catch {
                  setState({ status: 'tabFailed' });
                }
              } else {
                setState({ status: 'checkFailed' });
              }
            } catch {
              setState({ status: 'checkFailed' });
            } finally {
              busy.current = false;
            }
          }

          const checking = state?.status === 'checking';
          const problem = statuses[state?.status];
          return h('div', {
            style: { position: 'fixed', right: '1.4rem', bottom: '9rem', zIndex: 900, textAlign: 'right' },
          },
          problem && h('section', {
            'aria-label': 'ReviewGit 服务恢复',
            style: {
              width: 'min(22rem, calc(100vw - 2.8rem))', marginBottom: '.55rem', textAlign: 'left',
              padding: '1rem', border: '1px solid #72919d', borderRadius: '.85rem',
              background: '#f5fafb', color: '#16303c', boxShadow: '0 .5rem 2rem #071a2940',
            },
          },
          h('div', { role: 'status' },
            h('strong', null, problem[0]),
            h('p', { style: { margin: '.45rem 0 .65rem', lineHeight: 1.6 } }, problem[1])),
          state.launchCommand && h('code', {
            style: {
              display: 'block', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', userSelect: 'all',
              padding: '.55rem', borderRadius: '.4rem', background: '#e5eff1', marginBottom: '.7rem',
            },
          }, state.launchCommand),
          h('div', { style: { display: 'flex', flexWrap: 'wrap', gap: '.5rem' } },
            h('button', { type: 'button', style: primaryStyle, onClick: checkAndOpen }, '重新检查并打开'),
            h('button', {
              type: 'button', style: { ...primaryStyle, color: '#16303c', background: 'transparent' },
              onClick: () => setState(null),
            }, '关闭提示'))),
          h('button', {
            type: 'button', title: '打开 ReviewGit 项目总览', onClick: checkAndOpen,
            disabled: checking, 'aria-busy': checking, style: primaryStyle,
          }, checking ? '检查 ReviewGit 服务…' : '打开 ReviewGit'));
        }

        const primaryStyle = {
          borderRadius: '.65rem', border: '1px solid #537182', background: '#164e63',
          color: 'white', fontWeight: 600, padding: '.55rem .9rem', cursor: 'pointer',
        };

        ctx.slots.inject('shell.overlay', () => ctx.slots.register({
          name: 'shell.overlay', id: 'reviewgit-workbench', order: 61,
          label: 'ReviewGit 项目总览',
        }, ReviewGitEntry));
      },
    };
  },
});
