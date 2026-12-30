// Thin client for the Ezyrexipe backend. All TheMealDB traffic goes through it.

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.status = status;
  }
}

async function request(path, params = {}) {
  const url = new URL(`api/${path}`, document.baseURI);
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null) url.searchParams.set(k, v);

  let response;
  try {
    response = await fetch(url);
  } catch {
    throw new ApiError(navigator.onLine ? 'Could not reach the server.' : 'You are offline.');
  }
  if (!response.ok) {
    let detail = 'Something went wrong.';
    try {
      const body = await response.json();
      if (typeof body.detail === 'string') detail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(detail, response.status);
  }
  return response.json();
}

const recipeCache = new Map(); // id -> full recipe, for this page session
const remember = (recipes) => recipes.forEach((r) => recipeCache.set(r.id, r));
let areasCache;
let categoriesCache;

export const api = {
  async areas() {
    areasCache ??= request('areas').catch((e) => {
      areasCache = undefined;
      throw e;
    });
    return areasCache;
  },

  async categories() {
    categoriesCache ??= request('categories').catch((e) => {
      categoriesCache = undefined;
      throw e;
    });
    return categoriesCache;
  },

  async featured() {
    const recipes = await request('featured');
    remember(recipes);
    return recipes;
  },

  /** One page of the whole catalogue: { total, items }. */
  async dishes(offset = 0, limit = 24) {
    return request('dishes', { offset, limit });
  },

  async random() {
    const recipe = await request('random');
    remember([recipe]);
    return recipe;
  },

  async search(q) {
    const recipes = await request('search', { q });
    remember(recipes);
    return recipes;
  },

  /** Browse summaries by exactly one of {area, category, ingredient}. */
  browse(filter) {
    return request('recipes', filter);
  },

  async recipe(id) {
    id = String(id);
    if (recipeCache.has(id)) return recipeCache.get(id);
    const recipe = await request(`recipes/${encodeURIComponent(id)}`);
    remember([recipe]);
    return recipe;
  },

  /** Resolve many ids to full recipes (favorites, plan, diet filtering), chunked to keep URLs short. */
  async many(ids) {
    const wanted = [...new Set(ids.map(String))];
    const missing = wanted.filter((id) => !recipeCache.has(id));
    for (let i = 0; i < missing.length; i += 25) {
      remember(await request('recipes/batch', { ids: missing.slice(i, i + 25).join(',') }));
    }
    return wanted.map((id) => recipeCache.get(id)).filter(Boolean);
  },

  cached: (id) => recipeCache.get(String(id)),
};
