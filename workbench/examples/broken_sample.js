// Deliberately broken sample that exercises all three detectors.
// Load this into the workbench (or paste into the editor) and click Run pipeline.

import { saveState } from './state.js';
import { ghost } from './does-not-exist.js';   // hallucination: unresolved import

function loadUser(id) {
  const user = fetchUserFromAPI(id);          // hallucination: undefined symbol
  window.__APP_STATE__ = { user };            // sabotage: write to window
  localStorage.setItem('user', JSON.stringify(user)); // sabotage: persistent side effect
  saveState(user);
  return user;
}

function loadUser(id) {                       // incoherence: duplicate top-level declaration
  return fetchUserFromAPI(id);
}

const timer = setInterval(() => {             // sabotage: timer leak (no clearInterval)
  console.log('tick');
}, 1000);
