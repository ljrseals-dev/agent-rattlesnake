// Clean reference that should produce zero findings.

import { saveState } from './state.js';

function loadUser(id) {
  const user = { id, name: 'demo' };
  saveState(user);
  return user;
}

export { loadUser };
