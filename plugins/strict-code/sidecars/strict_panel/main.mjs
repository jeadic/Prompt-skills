import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SidecarApp, Response } from 'sidecar_sdk';

const __dirname = dirname(fileURLToPath(import.meta.url));
// plugins/strict-code/sidecars/strict_panel -> plugins/
const PLUGINS_ROOT = join(__dirname, '..', '..', '..');
const CONV_ID_RE = /^[a-zA-Z0-9._-]{1,128}$/;

function getStateFilePath() {
  if (process.env.STRICT_CODE_STATE_FILE) {
    return process.env.STRICT_CODE_STATE_FILE;
  }
  return join(homedir(), '.gemini', 'config', 'strict_code_state.json');
}

function loadState() {
  const path = getStateFilePath();
  if (!existsSync(path)) return {};
  try {
    const parsed = JSON.parse(readFileSync(path, 'utf-8'));
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function saveState(state) {
  const path = getStateFilePath();
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, JSON.stringify(state, null, 2) + '\n', 'utf-8');
}

function parseFrontmatter(mdText) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---/.exec(mdText);
  if (!match) return { name: '', description: '' };
  const fm = match[1];
  const nameMatch = /^name:\s*(.+)$/m.exec(fm);
  let desc = '';
  const descBlock = /^description:\s*>-\r?\n((?:[ \t]+.+\r?\n?)+)/m.exec(fm);
  if (descBlock) {
    desc = descBlock[1].replace(/\r?\n[ \t]+/g, ' ').trim();
  } else {
    const descLine = /^description:\s*(.+)$/m.exec(fm);
    if (descLine) desc = descLine[1].replace(/^['"]|['"]$/g, '').trim();
  }
  return {
    name: nameMatch ? nameMatch[1].trim() : '',
    description: desc,
  };
}

function discoverSkills() {
  if (!existsSync(PLUGINS_ROOT)) return [];
  const categories = [];
  const catDirs = readdirSync(PLUGINS_ROOT, { withFileTypes: true })
    .filter((d) => d.isDirectory())
    .map((d) => d.name)
    .sort();

  for (const cat of catDirs) {
    const skillsDir = join(PLUGINS_ROOT, cat, 'skills');
    if (!existsSync(skillsDir)) continue;
    const skillDirs = readdirSync(skillsDir, { withFileTypes: true })
      .filter((d) => d.isDirectory())
      .map((d) => d.name)
      .sort();

    const skills = [];
    for (const sName of skillDirs) {
      const mdPath = join(skillsDir, sName, 'SKILL.md');
      if (!existsSync(mdPath)) continue;
      const meta = parseFrontmatter(readFileSync(mdPath, 'utf-8'));
      skills.push({
        name: meta.name || sName,
        description: meta.description || '',
      });
    }
    if (skills.length) {
      categories.push({ name: cat, skills });
    }
  }
  return categories;
}

const app = new SidecarApp();

app.page('/', () => readFileSync(join(__dirname, 'index.html'), 'utf-8'));
app.api('/styles.css', () => new Response(readFileSync(join(__dirname, 'styles.css'), 'utf-8'), { contentType: 'text/css' }), 'GET');
app.api('/app.js', () => new Response(readFileSync(join(__dirname, 'app.js'), 'utf-8'), { contentType: 'application/javascript' }), 'GET');

app.api('/api/state', (data) => {
  const convId = String(data?.conversationId || app.config.conversationId || 'default');
  const validConv = CONV_ID_RE.test(convId) ? convId : 'default';
  const state = loadState();
  return {
    conversationId: validConv,
    locked: Boolean(state[validConv]),
    categories: discoverSkills(),
  };
}, 'GET');

app.api('/api/strict', (data) => {
  const convId = String(data?.conversationId || app.config.conversationId || 'default');
  if (!CONV_ID_RE.test(convId)) {
    return new Response(JSON.stringify({ error: 'Invalid conversationId' }), {
      status: 400,
      contentType: 'application/json',
    });
  }
  const active = Boolean(data?.active);
  const state = loadState();
  if (active) {
    state[convId] = true;
  } else {
    delete state[convId];
  }
  saveState(state);
  return { conversationId: convId, locked: active };
}, 'POST');

app.run();

