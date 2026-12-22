// Run with node tests/test_image_route.cjs. Only the Herdr host API is stubbed.
const assert = require('node:assert/strict');
const path = require('node:path');
const src = require('node:fs').readFileSync(path.join(__dirname, '../assets/image-paste/main.js'), 'utf8')
  .replace(/^import .*$/gm, '').split('export default')[0].replace(/^export /gm, '');

async function test(agent, remote, code, expected, change = false) {
  const address = remote ? 'remote/t1' : 't1';
  const calls = [];
  let current = address;
  const deps = {
    window: () => ({ platform: 'windows' }),
    focused: () => ({ terminal: current, space: 's' }),
    spaces: () => [{ id: 's', machine: remote ? 'remote' : null }],
    terminals: () => [{ address, agent }],
    appHome: () => 'root',
    exec: async (file) => {
      calls.push(file.split('/').pop());
      if (change) current = 't2';
      return { code };
    },
    notify: () => calls.push('warning'),
    run: (cmd, args) => calls.push(args ? [cmd, args.keys, args.terminal].join(':') : cmd),
  };
  await Function(...Object.keys(deps), src + '\nreturn paste();')(...Object.values(deps));
  assert.deepEqual(calls, expected);
}

(async () => {
  await test('codex', false, 0, ['has-image.exe', 'terminal.send_key:alt-v:t1']);
  await test('codex', false, 2, ['has-image.exe', 'terminal.paste']);
  await test('codex', false, 1, ['has-image.exe', 'warning']);
  await test('codex', false, 0, ['has-image.exe'], true);
  await test('claude-code', false, 0, ['clipimg.exe', 'terminal.paste']);
  await test('claude-code', false, 2, ['clipimg.exe', 'terminal.paste']);
  await test('codex', true, 0, ['terminal.paste']);
  await test('claude-code', true, 0, ['terminal.paste']);
})();
