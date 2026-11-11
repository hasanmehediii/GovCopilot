"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { prepare, publish } = require("./release.cjs");
const sha = "a".repeat(40);
const repo = { owner: "Owner", repo: "GovCopilot" };
const repository = { full_name: "Owner/GovCopilot" };

function fixture() {
  const state = { refs: [], releases: [], outputs: {}, createdTags: [], updates: [] };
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
    getReleaseByTag: async ({ tag }) => ({ data: state.releases.find((item) => item.tag_name === tag) ?? notFound() }),
    createRelease: async (input) => { state.releases.push({ ...input, id: 7 }); },
    generateReleaseNotes: async () => ({ data: { body: "Changes from the merged PR." } }),
    listReleases: async () => state.releases,
    updateRelease: async (input) => { state.updates.push(input); },
  };
  const github = { rest: { git, repos }, paginate: async (method, input) => method(input) };
  const context = { repo, payload: { workflow_run: { conclusion: "success", event: "push",
    head_branch: "main", head_repository: repository, head_sha: sha, html_url: "https://example.test/ci" } } };
  const core = { setOutput: (key, value) => { state.outputs[key] = value; }, info: () => {} };
  return { state, github, context, core };
}

test("first verified dev promotion reserves v1 and a draft", async () => {
  const f = fixture();
  await prepare(f);
  assert.deepEqual(f.state.outputs, { publish: "true", tag: "v1", sha });
  assert.equal(f.state.releases[0].draft, true);
  assert.equal(f.state.releases[0].name, "GovCopilot V1");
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
  ["feature PR", (f) => { f.state.pulls[0].head.ref = "feat/test"; }],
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
  await publish({ ...f, tag: "v1", sha });
  const result = f.state.updates[0];
  assert.equal(result.draft, false);
  for (const image of ["api", "web", "ocr"]) {
    assert.ok(result.body.includes(`ghcr.io/owner/govcopilot-${image}:v1`));
  }
  await assert.rejects(publish({ ...f, tag: "v1", sha: "b".repeat(40) }), /tested commit/);
});

test("finishing an older release does not mark it latest", async () => {
  const f = fixture();
  await prepare(f);
  f.state.releases.push({ tag_name: "v2", draft: false });
  await publish({ ...f, tag: "v1", sha });
  assert.equal(f.state.updates[0].make_latest, "false");
});
