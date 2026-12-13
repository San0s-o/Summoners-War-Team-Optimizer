const assert = require('node:assert/strict');
const { EventEmitter, once } = require('node:events');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');
const plugin = require('../plugin');

test('only opted-in complete profile exports replace the local SWTO inbox', async (t) => {
  const inbox = await fs.mkdtemp(path.join(os.tmpdir(), 'swto-swex-'));
  t.after(() => fs.rm(inbox, { recursive: true, force: true }));
  const target = path.join(inbox, 'account.json');
  const proxy = new EventEmitter();
  proxy.log = (entry) => proxy.emit('logged', entry);
  const options = { ...plugin.defaultConfig, inboxPath: inbox };
  plugin.init(proxy, { Config: { Plugins: { [plugin.pluginName]: options } } });

  const profile = {
    wizard_info: { wizard_id: 123 },
    building_list: [],
    unit_list: [{ unit_id: 1, unit_master_id: 17612, runes: { 10: { rune_id: 10 } } }],
    runes: { 20: { rune_id: 20 } },
    artifacts: [{ artifact_id: 30 }],
    relics: [{ rid: 40 }],
  };
  proxy.emit('HubUserLogin', {}, profile);
  assert.deepEqual(await fs.readdir(inbox), []);
  options.enabled = true;
  proxy.emit('VisitFriend', {}, profile);
  proxy.emit('HubUserLogin', {}, { ...profile, building_list: undefined });
  assert.deepEqual(await fs.readdir(inbox), []);

  const imported = once(proxy, 'logged');
  proxy.emit('HubUserLogin', {}, profile);
  assert.equal((await imported)[0].type, 'success');
  const result = JSON.parse(await fs.readFile(target, 'utf8'));
  assert.deepEqual(result, {
    ...profile,
    unit_list: [{ ...profile.unit_list[0], runes: [{ rune_id: 10 }] }],
    runes: [{ rune_id: 20 }],
  });
  assert.deepEqual(profile.runes, { 20: { rune_id: 20 } });

  const replaced = once(proxy, 'logged');
  proxy.emit('GuestLogin', {}, { ...profile, wizard_info: { wizard_id: 456 } });
  assert.equal((await replaced)[0].type, 'success');
  assert.equal(JSON.parse(await fs.readFile(target, 'utf8')).wizard_info.wizard_id, 456);
  assert.deepEqual(await fs.readdir(inbox), ['account.json']);
});

test('ordinary game menu responses save only validated rune statistics per monster', async (t) => {
  const inbox = await fs.mkdtemp(path.join(os.tmpdir(), 'swto-swex-stats-'));
  t.after(() => fs.rm(inbox, { recursive: true, force: true }));
  const proxy = new EventEmitter();
  proxy.log = (entry) => proxy.emit('logged', entry);
  const options = { ...plugin.defaultConfig, inboxPath: inbox };
  plugin.init(proxy, { Config: { Plugins: { [plugin.pluginName]: options } } });
  const request = { unit_master_id: 31214, favorite_type: 0 };
  const response = {
    ret_code: 0,
    this_server_id: 6,
    tvalue: 1780000000,
    runeset: [{ set_list: [13, 15], count: 457 }, { set_list: [13, 14], count: 212 }, null],
    primary_effect: [{ slot_id: 6, effect_id: 2, count: 1413, extra: true }],
    secondary_effect: [{ slot_id: 6, effect_id: 8, count: 100 }, { slot_id: 9, effect_id: 8, count: 200 }],
    ignored_metadata: 'discarded',
  };
  const command = 'getUnitStatsRuneInfo';
  proxy.emit(command, request, response);
  options.enabled = true;
  proxy.emit(command, request, { ...response, ret_code: 1 });
  proxy.emit(command, { ...request, favorite_type: 1 }, response);
  assert.deepEqual(await fs.readdir(inbox), []);

  const saved = once(proxy, 'logged');
  proxy.emit(command, request, response);
  assert.equal((await saved)[0].type, 'success');
  const target = path.join(inbox, 'rune-stats', '31214.json');
  const read = async () => JSON.parse(await fs.readFile(target, 'utf8'));
  assert.deepEqual(await read(), {
    monster_id: 31214,
    server_id: 6,
    observed_at: 1780000000,
    runeset: response.runeset.slice(0, 2),
    primary_effect: [{ slot_id: 6, effect_id: 2, count: 1413 }],
    secondary_effect: [{ slot_id: 6, effect_id: 8, count: 100 }],
  });

  const other = once(proxy, 'logged');
  proxy.emit(command, request, { ...response, runeset: [] });
  proxy.emit(command, { ...request, unit_master_id: 10001 }, response);
  assert.equal((await other)[0].type, 'success');
  assert.equal((await read()).runeset.length, 2);
  assert.deepEqual((await fs.readdir(path.dirname(target))).sort(), ['10001.json', '31214.json']);
});

test('artifact statistics stay separate and contain only aggregate effects', async (t) => {
  const inbox = await fs.mkdtemp(path.join(os.tmpdir(), 'swto-swex-artifacts-'));
  t.after(() => fs.rm(inbox, { recursive: true, force: true }));
  const proxy = new EventEmitter();
  proxy.log = (entry) => proxy.emit('logged', entry);
  const options = { ...plugin.defaultConfig, inboxPath: inbox, enabled: true };
  plugin.init(proxy, { Config: { Plugins: { [plugin.pluginName]: options } } });

  const command = 'getUnitStatsArtifactInfo';
  const request = { unit_master_id: 31214, request_type: 1 };
  const response = {
    ret_code: 0,
    this_server_id: 6,
    favorite_type: 0,
    tvalue: 1780000000,
    wizard_id: 123,
    primary_effect: [{ slot_id: 1, effect_id: 100, count: 40, extra: true }],
    secondary_effect: [{ slot_id: 2, effect_id: 305, count: 20 }, { slot_id: 3, effect_id: 305, count: 20 }],
  };
  proxy.emit(command, { ...request, favorite_type: 1 }, response);
  proxy.emit(command, request, { ...response, primary_effect: [], secondary_effect: [] });
  assert.deepEqual(await fs.readdir(inbox), []);

  const saved = once(proxy, 'logged');
  proxy.emit(command, request, response);
  assert.equal((await saved)[0].type, 'success');
  assert.deepEqual(await fs.readdir(inbox), ['artifact-stats']);
  const result = JSON.parse(await fs.readFile(path.join(inbox, 'artifact-stats', '31214.json'), 'utf8'));
  assert.deepEqual(result, {
    monster_id: 31214,
    server_id: 6,
    observed_at: 1780000000,
    primary_effect: [{ slot_id: 1, effect_id: 100, count: 40 }],
    secondary_effect: [{ slot_id: 2, effect_id: 305, count: 20 }],
  });
});
