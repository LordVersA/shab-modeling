// Only import a trusted local production style module.
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const {SURFACES, LOOKS} = await import(pathToFileURL(process.argv[2] ?? '../3d/future/style.js'));
const styles = {};
for (const [name, {palette}] of Object.entries(LOOKS)) {
  styles[name] = {};
  for (const [surface, {role, roughness, value = 1}] of Object.entries(SURFACES)) {
    if (!/^#[a-f0-9]{6}$/i.test(palette[role]) || !Number.isFinite(value) ||
        !Number.isFinite(roughness)) throw Error(name + '/' + surface);
    styles[name][surface] = [palette[role], roughness, value];
  }
}
writeFileSync(new URL('./shab_modeling/styles.json', import.meta.url), JSON.stringify(styles, null, 2)+'\n');
