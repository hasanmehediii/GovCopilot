"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { prepare, publish } = require("./release.cjs");
const sha = "a".repeat(40);
const ciUrl = "https://example.test/ci";
const repo = { owner: "Owner", repo: "GovCopilot" };
const repository = { full_name: "Owner/GovCopilot" };

function fixture() {
  const state = { refs: [], releases: [], outputs: {}, createdTags: [], updates: [] };
  state.commits = [{ sha, commit: { message: "feat: initial milestone\n\nIncludes Bengali OCR." } }];
  state.comparisons = [];
  state.ancestors = new Set();
  state.parents = [];
  const promotion = { number: 42, merged_at: "2026-11-12T00:00:00Z", merge_commit_sha: sha,
    head: { ref: "dev", repo: repository }, base: { ref: "main", repo: repository } };
  state.pulls = [promotion];
  const notFound = () => { throw Object.assign(new Error("Not found"), { status: 404 }); };
  const git = {
    listMatchingRefs: async () => state.refs,
    getRef: async ({ ref }) => ({ data: state.refs.find((item) => item.ref === `refs/${ref}`) ?? notFound() }),
    createRef: async ({ ref, sha: commit }) => {
      state.createdTags.push(ref);
      state.refs.push({ ref, object: { type: "commit", sha: commit } });
    },
  };
  const repos = {
    listPullRequestsAssociatedWithCommit: async () => state.pulls,
    getCommit: async () => ({ data: { parents: state.parents.map((sha) => ({ sha })) } }),
    getReleaseByTag: async ({ tag }) => ({ data: state.releases.find((item) => item.tag_name === tag && !item.draft) ?? notFound() }),
    createRelease: async (input) => { state.releases.push({ ...input, id: 7 }); },
    listCommits: async () => state.commits,
    compareCommitsWithBasehead: async (input) => {
      state.comparisons.push(input);
      const status = input.per_page === 1 && !state.ancestors.has(input.basehead) ? "diverged" : "ahead";
      return { data: { status, commits: state.commits, total_commits: state.commits.length } };
    },
    listReleases: async () => state.releases,
    updateRelease: async (input) => {
      state.updates.push(input);
      Object.assign(state.releases.find((item) => item.id === input.release_id), input);
    },
  };
  const github = { rest: { git, repos }, paginate: async (method, input) => method(input) };
  const context = { repo, payload: { workflow_run: { conclusion: "success", event: "push",
    head_branch: "main", head_repository: repository, head_sha: sha, html_url: ciUrl } } };
  const core = { setOutput: (key, value) => { state.outputs[key] = value; }, info: () => {} };
  return { state, github, context, core };
}

test("first verified dev promotion reserves v1 and a draft", async () => {
  const f = fixture();
  await prepare(f);
  assert.deepEqual(f.state.outputs, { publish: "true", tag: "v1", sha, ci_url: ciUrl });
  assert.equal(f.state.releases[0].draft, true);
  assert.equal(f.state.releases[0].name, "GovCopilot V1");
  assert.match(f.state.releases[0].body, /feat: initial milestone/);
  assert.match(f.state.releases[0].body, /Includes Bengali OCR/);
  assert.match(f.state.releases[0].body, /\/commits\/v1/);
});

test("a main fast-forward to dev releases even if dev has advanced since the push", async () => {
  const f = fixture();
  f.state.pulls = [];
  f.state.ancestors.add(`${sha}...dev`);
  await prepare(f);
  assert.equal(f.state.outputs.publish, "true");
  assert.equal(f.state.outputs.sha, sha);
});

test("a CLI merge releases when its second parent introduces dev history", async () => {
  const f = fixture();
  const previousMain = "b".repeat(40);
  const mergedDev = "c".repeat(40);
  f.state.pulls = [];
  f.state.parents = [previousMain, mergedDev];
  f.state.ancestors.add(`${mergedDev}...dev`);
  await prepare(f);
  assert.equal(f.state.outputs.publish, "true");
});

test("a CLI merge cannot release when its dev parent is already in main", async () => {
  const f = fixture();
  const previousMain = "b".repeat(40);
  const mergedDev = "c".repeat(40);
  f.state.pulls = [];
  f.state.parents = [previousMain, mergedDev];
  f.state.ancestors.add(`${mergedDev}...dev`);
  f.state.ancestors.add(`${mergedDev}...${previousMain}`);
  await prepare(f);
  assert.equal(f.state.outputs.publish, "false");
});

test("manual release requires successful push CI for the selected main commit", async () => {
  const f = fixture();
  const run = f.context.payload.workflow_run;
  f.context.payload = {};
  Object.assign(f.context, { eventName: "workflow_dispatch", ref: "refs/heads/main", sha });
  await assert.rejects(prepare({ ...f, run: { ...run, head_sha: "b".repeat(40) } }), /selected main commit/);
  await prepare({ ...f, run: { ...run, conclusion: "failure" } });
  assert.equal(f.state.releases.length, 0);
  await prepare({ ...f, run });
  assert.equal(f.state.outputs.publish, "true");
  assert.equal(f.state.outputs.ci_url, ciUrl);
  await publish({ ...f, tag: f.state.outputs.tag, sha, ciUrl: f.state.outputs.ci_url });
  assert.match(f.state.updates[0].body, /CI: https:\/\/example\.test\/ci/);
});

test("numbering uses maximum version, ignores unrelated tags and reuses interrupted releases", async () => {
  const f = fixture();
  f.state.refs = ["v2", "v10", "v3", "v1.2.0"].map((tag) => ({ ref: `refs/tags/${tag}`,
    object: { type: "commit", sha: "b".repeat(40) } }));
  await prepare(f);
  assert.equal(f.state.outputs.tag, "v11");
  await prepare(f);
  assert.equal(f.state.createdTags.length, 1);
  assert.equal(f.state.releases.length, 1);
});

test("simultaneous merges retry atomic tag collisions", async () => {
  const f = fixture();
  const original = f.github.rest.git.createRef;
  f.github.rest.git.createRef = async (input) => {
    if (!f.state.refs.length) {
      f.state.refs.push({ ref: "refs/tags/v1", object: { type: "commit", sha: "b".repeat(40) } });
      throw Object.assign(new Error("Already exists"), { status: 422 });
    }
    return original(input);
  };
  await prepare(f);
  assert.equal(f.state.outputs.tag, "v2");
});

for (const [name, mutate] of [
  ["failed CI", (f) => { f.context.payload.workflow_run.conclusion = "failure"; }],
  ["PR CI", (f) => { f.context.payload.workflow_run.event = "pull_request"; }],
  ["manual CI", (f) => { f.context.payload.workflow_run.event = "workflow_dispatch"; }],
  ["dev push", (f) => { f.context.payload.workflow_run.head_branch = "dev"; }],
  ["fork CI", (f) => { f.context.payload.workflow_run.head_repository = { full_name: "Fork/GovCopilot" }; }],
  ["direct main push", (f) => { f.state.pulls = []; }],
  ["feature PR", (f) => { f.state.pulls[0].head.ref = "feat/test"; f.state.ancestors.add(`${sha}...dev`); }],
  ["unmerged PR", (f) => { f.state.pulls[0].merged_at = null; }],
  ["different commit", (f) => { f.state.pulls[0].merge_commit_sha = "b".repeat(40); }],
  ["fork dev branch", (f) => { f.state.pulls[0].head.repo = { full_name: "Fork/GovCopilot" }; }],
]) {
  test(`${name} cannot create a release or tag`, async () => {
    const f = fixture();
    mutate(f);
    await prepare(f);
    assert.equal(f.state.outputs.publish, "false");
    assert.equal(f.state.createdTags.length, 0);
    assert.equal(f.state.releases.length, 0);
  });
}

test("rerunning a published merge does not create or publish a second version", async () => {
  const f = fixture();
  await prepare(f);
  f.state.releases[0].draft = false;
  await prepare(f);
  assert.equal(f.state.outputs.publish, "false");
  assert.equal(f.state.createdTags.length, 1);
});

test("publishing includes all three lowercase GHCR names and verifies commit identity", async () => {
  const f = fixture();
  await prepare(f);
  await publish({ ...f, tag: "v1", sha, ciUrl });
  const result = f.state.updates[0];
  assert.equal(result.draft, false);
  for (const image of ["api", "web", "ocr"]) {
    assert.ok(result.body.includes(`ghcr.io/owner/govcopilot-${image}:v1`));
  }
  await assert.rejects(publish({ ...f, tag: "v1", sha: "b".repeat(40), ciUrl }), /tested commit/);
});

test("finishing an older release does not mark it latest", async () => {
  const f = fixture();
  await prepare(f);
  f.state.releases.push({ tag_name: "v2", draft: false });
  await publish({ ...f, tag: "v1", sha, ciUrl });
  assert.equal(f.state.updates[0].make_latest, "false");
});

test("notes use commits since the preceding ancestor tag, including all comparison pages", async () => {
  const f = fixture();
  f.state.refs = ["v1", "v2"].map((tag) => ({ ref: `refs/tags/${tag}`,
    object: { type: "commit", sha: "b".repeat(40) } }));
  f.github.rest.repos.compareCommitsWithBasehead = async ({ basehead, page }) => {
    f.state.comparisons.push({ basehead, page });
    if (basehead === `v2...${sha}`) return { data: { status: "diverged", commits: [], total_commits: 0 } };
    return { data: { status: "ahead", total_commits: 101,
      commits: page === 1 ? Array.from({ length: 100 }, () => f.state.commits[0]) :
        [{ sha: "c".repeat(40), commit: { message: "fix: final page of changes" } }] } };
  };
  await prepare(f);
  assert.equal(f.state.outputs.tag, "v3");
  assert.deepEqual(f.state.comparisons, [
    { basehead: `v2...${sha}`, page: 1 }, { basehead: `v1...${sha}`, page: 1 }, { basehead: `v1...${sha}`, page: 2 },
  ]);
  assert.match(f.state.releases[0].body, /final page of changes/);
  assert.match(f.state.releases[0].body, /\/compare\/v1\.\.\.v3/);
});

test("draft edits survive preparation retries and publication", async () => {
  const f = fixture();
  await prepare(f);
  f.state.releases[0].body = "## Reviewed notes\n\nManually edited by the maintainer.";
  await prepare(f);
  assert.equal(f.state.releases.length, 1);
  assert.equal(f.state.updates.length, 0);
  await publish({ ...f, tag: "v1", sha, ciUrl });
  assert.ok(f.state.updates[0].body.startsWith("## Reviewed notes\n\nManually edited by the maintainer."));
  assert.doesNotMatch(f.state.updates[0].body, /initial milestone/);
});

for (const body of ["", `Preparing containers for dev -> main PR #42.\n\nCommit: ${sha}`]) {
  test(`publication backfills ${body ? "legacy placeholder" : "empty"} draft notes`, async () => {
    const f = fixture();
    await prepare(f);
    f.state.releases[0].body = body;
    await publish({ ...f, tag: "v1", sha, ciUrl });
    assert.match(f.state.updates[0].body, /feat: initial milestone/);
    assert.doesNotMatch(f.state.updates[0].body, /Preparing containers/);
  });
}

test("preparation backfills a legacy draft instead of duplicating it", async () => {
  const f = fixture();
  await prepare(f);
  f.state.releases[0].body = `Preparing containers for dev -> main PR #42.\n\nCommit: ${sha}`;
  await prepare(f);
  assert.equal(f.state.releases.length, 1);
  assert.equal(f.state.updates.length, 1);
  assert.match(f.state.releases[0].body, /feat: initial milestone/);
});

test("release lookup surfaces API errors rather than treating them as missing drafts", async () => {
  const f = fixture();
  f.github.rest.repos.getReleaseByTag = async () => {
    throw Object.assign(new Error("Forbidden"), { status: 403 });
  };
  await assert.rejects(prepare(f), /Forbidden/);
  assert.equal(f.state.releases.length, 0);
});
