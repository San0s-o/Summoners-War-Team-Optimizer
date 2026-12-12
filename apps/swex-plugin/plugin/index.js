const { randomUUID } = require('node:crypto');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { setTimeout: delay } = require('node:timers/promises');

const pluginName = 'SWTOAutoImport';

function inboxDirectory(configuredPath) {
  if (configuredPath?.trim()) return path.resolve(configuredPath.trim());

  const dataRoot = process.env.LOCALAPPDATA || process.env.APPDATA || path.join(os.homedir(), '.config');
  const appData = process.env.SWOT_DATA_DIR?.trim()
    || path.join(dataRoot, process.env.SWOT_DATA_APP_NAME?.trim() || 'SWTO');
  return path.join(appData, 'swex-inbox');
}

function withRuneArray(record) {
  const runes = record?.runes;
  if (!runes || typeof runes !== 'object' || Array.isArray(runes)) return record;
  return { ...record, runes: Object.values(runes) };
}

async function writeExport(directory, filename, json) {
  await fs.mkdir(directory, { recursive: true, mode: 0o700 });
  const transferPath = path.join(directory, `.${randomUUID()}.tmp`);
  const outputPath = path.join(directory, filename);
  try {
    await fs.writeFile(transferPath, json, { flag: 'wx', mode: 0o600 });
    for (let attempt = 0; ; attempt += 1) {
      try {
        await fs.rename(transferPath, outputPath);
        break;
      } catch (error) {
        if (attempt === 2 || !['EPERM', 'EACCES', 'EBUSY'].includes(error.code)) throw error;
        // Windows readers can briefly hold the previous file open during an import.
        await delay(80);
      }
    }
  } finally {
    await fs.rm(transferPath, { force: true });
  }
}

function isPositiveInteger(value) {
  return Number.isSafeInteger(value) && value > 0;
}

function runeEffects(rows) {
  if (!Array.isArray(rows)) return [];
  return rows.filter((row) => row && isPositiveInteger(row.slot_id) && row.slot_id <= 6
    && isPositiveInteger(row.effect_id) && isPositiveInteger(row.count))
    .map(({ slot_id, effect_id, count }) => ({ slot_id, effect_id, count }));
}

module.exports = {
  pluginName,
  pluginDescription: 'Makes your own profile available to Summoners War Team Optimizer on this computer.',
  defaultConfig: { enabled: false, inboxPath: '' },
  defaultConfigDetails: {
    inboxPath: { label: 'SWTO inbox folder (leave empty for the default)' },
  },
  init(proxy, config) {
    let pending = Promise.resolve();

    function onLogin(_request, profile) {
      const options = config.Config.Plugins[pluginName];
      if (!options?.enabled || !profile?.wizard_info?.wizard_id || !Array.isArray(profile.building_list)
          || !Array.isArray(profile.unit_list) || !profile.runes || typeof profile.runes !== 'object') return;

      const exportData = {
        ...withRuneArray(profile),
        unit_list: profile.unit_list.map(withRuneArray),
      };
      if (Array.isArray(profile.unit_storage_normal_list)) {
        exportData.unit_storage_normal_list = profile.unit_storage_normal_list.map(withRuneArray);
      }
      const json = JSON.stringify(exportData);
      const directory = inboxDirectory(options.inboxPath);

      pending = pending.then(async () => {
        try {
          await writeExport(directory, 'account.json', json);
          proxy.log({ type: 'success', source: 'plugin', name: pluginName, message: 'Profile ready for SWTO import.' });
        } catch (error) {
          proxy.log({ type: 'error', source: 'plugin', name: pluginName, message: `Could not save SWTO profile (${error.code || 'file error'}).` });
        }
      });
    }

    function onRuneStats(request, response) {
      const options = config.Config.Plugins[pluginName];
      const monsterId = request?.unit_master_id;
      if (!options?.enabled || !isPositiveInteger(monsterId) || request.favorite_type !== 0
          || response?.ret_code !== 0 || !Array.isArray(response.runeset)) return;

      const sets = response.runeset.filter((row) => row && isPositiveInteger(row.count)
        && Array.isArray(row.set_list) && row.set_list.length >= 1 && row.set_list.length <= 3
        && row.set_list.every(isPositiveInteger))
        .map(({ set_list, count }) => ({ set_list, count }));
      if (!sets.length) return;

      const json = JSON.stringify({
        monster_id: monsterId,
        ...(isPositiveInteger(response.this_server_id) && isPositiveInteger(response.tvalue)
          ? { server_id: response.this_server_id, observed_at: response.tvalue } : {}),
        runeset: sets,
        primary_effect: runeEffects(response.primary_effect),
        secondary_effect: runeEffects(response.secondary_effect),
      });
      const directory = path.join(inboxDirectory(options.inboxPath), 'rune-stats');
      pending = pending.then(async () => {
        try {
          await writeExport(directory, `${monsterId}.json`, json);
          proxy.log({ type: 'success', source: 'plugin', name: pluginName, message: `Rune statistics saved for monster ${monsterId}.` });
        } catch (error) {
          proxy.log({ type: 'error', source: 'plugin', name: pluginName, message: `Could not save rune statistics (${error.code || 'file error'}).` });
        }
      });
    }

    proxy.on('HubUserLogin', onLogin);
    proxy.on('GuestLogin', onLogin);
    proxy.on('getUnitStatsRuneInfo', onRuneStats);
  },
};
