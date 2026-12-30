// Persisted user state (favorites, pantry, shopping list, meal plan, preferences).
// Favorites and the plan store recipe *ids*, so they keep working across sessions;
// full recipes are fetched on demand from the API.

const NS = 'ezyrexipe:v1:';

function read(key, fallback) {
  try {
    const value = localStorage.getItem(NS + key);
    return value === null ? fallback : JSON.parse(value);
  } catch {
    return fallback; // storage blocked or corrupted: start fresh instead of crashing
  }
}

function write(key, value) {
  try {
    localStorage.setItem(NS + key, JSON.stringify(value));
  } catch {
    /* quota or privacy mode: state still works in memory for this session */
  }
}

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export const MEALS = ['breakfast', 'lunch', 'dinner'];

const bus = new EventTarget();
const emit = () => bus.dispatchEvent(new Event('change'));

const asArray = (v) => (Array.isArray(v) ? v : []);
const prefersLight = () => window.matchMedia?.('(prefers-color-scheme: light)').matches;

const state = {
  favorites: asArray(read('favorites', [])).map(String),
  pantry: asArray(read('pantry', [])).map(String),
  list: asArray(read('list', [])),
  plan: read('plan', {}) ?? {},
  prefs: { theme: prefersLight() ? 'light' : 'dark', textSize: 'standard', units: 'metric', ...(read('prefs', {}) ?? {}) },
};

function save(key) {
  write(key, state[key]);
  emit();
}

export const store = {
  state,
  onChange: (fn) => bus.addEventListener('change', fn),

  // favorites
  isFavorite: (id) => state.favorites.includes(String(id)),
  toggleFavorite(id) {
    id = String(id);
    const had = state.favorites.includes(id);
    state.favorites = had ? state.favorites.filter((f) => f !== id) : [id, ...state.favorites];
    save('favorites');
    return !had;
  },

  // pantry
  addPantry(item) {
    item = item.trim().toLowerCase().slice(0, 40);
    if (!item || state.pantry.includes(item)) return false;
    state.pantry = [...state.pantry, item];
    save('pantry');
    return true;
  },
  removePantry(item) {
    state.pantry = state.pantry.filter((p) => p !== item);
    save('pantry');
  },
  clearPantry() {
    state.pantry = [];
    save('pantry');
  },

  // shopping list
  addToList(ingredients) {
    let added = 0;
    for (const ing of ingredients) {
      const existing = state.list.find((i) => i.name.toLowerCase() === ing.name.toLowerCase());
      if (!existing) {
        state.list.push({ name: ing.name, measure: ing.measure ?? '', aisle: ing.aisle ?? 'Other', checked: false });
        added += 1;
      } else if (ing.measure && !existing.measure.includes(ing.measure)) {
        existing.measure = existing.measure ? `${existing.measure} + ${ing.measure}` : ing.measure;
      }
    }
    save('list');
    return added;
  },
  toggleListItem(index) {
    if (state.list[index]) state.list[index].checked = !state.list[index].checked;
    save('list');
  },
  removeListItem(index) {
    state.list.splice(index, 1);
    save('list');
  },
  clearChecked() {
    state.list = state.list.filter((i) => !i.checked);
    save('list');
  },
  clearList() {
    state.list = [];
    save('list');
  },

  // meal plan
  setPlan(day, meal, recipe) {
    state.plan = { ...state.plan, [`${day}-${meal}`]: { id: String(recipe.id), name: recipe.name } };
    save('plan');
  },
  clearPlan(day, meal) {
    const { [`${day}-${meal}`]: _removed, ...rest } = state.plan;
    state.plan = rest;
    save('plan');
  },
  clearWholePlan() {
    state.plan = {};
    save('plan');
  },

  // preferences
  setPref(key, value) {
    state.prefs = { ...state.prefs, [key]: value };
    save('prefs');
  },
};
