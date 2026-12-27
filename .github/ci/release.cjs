"use strict";

const version = (tag) => /^v([1-9]\d*)$/.test(tag) ? Number(tag.slice(1)) : 0;

async function releaseForTag(github, repo, tag) {
  try {
    return (await github.rest.repos.getReleaseByTag({ ...repo, tag })).data;
  } catch (error) {
    if (error.status !== 404) throw error;
    // The by-tag endpoint only returns published releases. Drafts must be
    // discovered through the authenticated release list, including on retries.
    const releases = await github.paginate(github.rest.repos.listReleases,
      { ...repo, per_page: 100 });
    return releases.find((release) => release.tag_name === tag);
  }
}

async function commitNotes(github, repo, tag, sha) {
  const refs = await github.paginate(github.rest.git.listMatchingRefs,
    { ...repo, ref: "tags/v", per_page: 100 });
  const previous = refs.map((ref) => ref.ref.replace(/^refs\/tags\//, ""))
    .filter((name) => version(name) && version(name) < version(tag))
    .sort((a, b) => version(b) - version(a));
  let commits;
  let base;
  for (const candidate of previous) {
    const { data } = await github.rest.repos.compareCommitsWithBasehead({ ...repo,
      basehead: `${candidate}...${sha}`, per_page: 100, page: 1 });
    // Concurrent promotions can reserve numbers out of ancestry order.
    if (!["ahead", "identical"].includes(data.status)) continue;
    base = candidate;
    commits = [...data.commits];
    for (let page = 2; commits.length < data.total_commits; page++) {
      const next = (await github.rest.repos.compareCommitsWithBasehead({ ...repo,
        basehead: `${base}...${sha}`, per_page: 100, page })).data.commits;
      if (!next.length) throw new Error("Incomplete commit history for release notes.");
      commits.push(...next);
    }
    break;
  }
  if (!commits) {
    commits = await github.paginate(github.rest.repos.listCommits,
      { ...repo, sha, per_page: 100 });
  }
  const url = `https://github.com/${repo.owner}/${repo.repo}`;
  const changes = commits.map((item) => {
    const [subject, ...body] = item.commit.message.trim().split(/\r?\n/);
    const detail = body.length ? `\n${body.map((line) => `  ${line}`).join("\n")}` : "";
    return `- ${subject} ([${item.sha.slice(0, 7)}](${url}/commit/${item.sha}))${detail}`;
  });
  const history = base ? `${url}/compare/${base}...${tag}` : `${url}/commits/${tag}`;
  return `## Changes\n\n${changes.join("\n") || "No new commits."}\n\n[Full history](${history})`;
}

const needsNotes = (body) => !body?.trim() ||
  /^Preparing containers for dev -> main PR #\d+\.\n\nCommit: [0-9a-f]{40}$/.test(body.trim());

async function isAncestor(github, repo, base, head) {
  const { data } = await github.rest.repos.compareCommitsWithBasehead({
    ...repo, basehead: `${base}...${head}`, per_page: 1,
  });
  return data.status === "ahead" || data.status === "identical";
}

async function isDevPromotion(github, repo, fullName, sha) {
  const pulls = await github.paginate(github.rest.repos.listPullRequestsAssociatedWithCommit,
    { ...repo, commit_sha: sha, per_page: 100 });
  const mainMerges = pulls.filter((pr) => pr.merged_at && pr.merge_commit_sha === sha &&
    pr.base.ref === "main" && pr.base.repo?.full_name === fullName);
  if (mainMerges.length) {
    return mainMerges.some((pr) => pr.head.ref === "dev" && pr.head.repo?.full_name === fullName);
  }

  // A CLI fast-forward leaves the exact main revision in dev's history.
  if (await isAncestor(github, repo, sha, "dev")) return true;

  // A two-parent CLI merge records the dev revision as its second parent.
  const { data: { parents } } = await github.rest.repos.getCommit({ ...repo, ref: sha });
  if (parents.length !== 2) return false;
  const [previousMain, mergedDev] = parents;
  return await isAncestor(github, repo, mergedDev.sha, "dev") &&
    !(await isAncestor(github, repo, mergedDev.sha, previousMain.sha));
}

async function prepare({ github, context, core, run = context.payload.workflow_run }) {
  const fullName = `${context.repo.owner}/${context.repo.repo}`;
  core.setOutput("publish", "false");
  if (context.eventName === "workflow_dispatch" &&
      (context.ref !== "refs/heads/main" || run?.head_sha !== context.sha)) {
    throw new Error("Manual release requires push CI for the selected main commit.");
  }
  if (run?.conclusion !== "success" || run.event !== "push" ||
      run.head_branch !== "main" || run.head_repository?.full_name !== fullName) {
    core.info("This CI run is not eligible for a release.");
    return;
  }
  const repo = context.repo;
  const sha = run.head_sha;
  if (!(await isDevPromotion(github, repo, fullName, sha))) {
    core.info("No dev promotion matches this main commit.");
    return;
  }

  // Atomic createRef resolves races between separate merges; no global concurrency
  // queue can replace and silently discard a pending release.
  let tag;
  for (let attempt = 0; attempt < 10; attempt++) {
    const refs = await github.paginate(github.rest.git.listMatchingRefs,
      { ...repo, ref: "tags/v", per_page: 100 });
    let maximum = 0;
    for (const ref of refs) {
      const name = ref.ref.replace(/^refs\/tags\//, "");
      const number = version(name);
      if (!number) continue;
      maximum = Math.max(maximum, number);
      // Also honor pre-existing annotated version tags.
      let object = ref.object;
      while (object.type === "tag") {
        object = (await github.rest.git.getTag({ ...repo, tag_sha: object.sha })).data.object;
      }
      if (object.sha === sha) tag = name;
    }
    if (tag) break;
    const candidate = `v${maximum + 1}`;
    try {
      await github.rest.git.createRef({ ...repo, ref: `refs/tags/${candidate}`, sha });
      tag = candidate;
      break;
    } catch (error) {
      if (error.status !== 422) throw error;
      // Only retry a genuine duplicate-tag race; surface ruleset/permission errors.
      await github.rest.git.getRef({ ...repo, ref: `tags/${candidate}` });
    }
  }
  if (!tag) throw new Error("Could not reserve a release tag after 10 concurrent attempts.");
  const existing = await releaseForTag(github, repo, tag);
  if (existing && !existing.draft) {
    core.info(`${tag} is already published; nothing to do.`);
    return;
  }
  if (!existing) {
    await github.rest.repos.createRelease({ ...repo, tag_name: tag,
      target_commitish: sha, name: `GovCopilot V${version(tag)}`, draft: true,
      body: await commitNotes(github, repo, tag, sha) });
  } else if (needsNotes(existing.body)) {
    await github.rest.repos.updateRelease({ ...repo, release_id: existing.id,
      body: await commitNotes(github, repo, tag, sha) });
  }
  core.setOutput("tag", tag);
  core.setOutput("sha", sha);
  core.setOutput("ci_url", run.html_url);
  core.setOutput("publish", "true");
}

async function publish({ github, context, core, tag, sha, ciUrl }) {
  if (!version(tag) || !/^[0-9a-f]{40}$/.test(sha)) throw new Error("Invalid release inputs.");
  const repo = context.repo;
  const ref = (await github.rest.git.getRef({ ...repo, ref: `tags/${tag}` })).data;
  let object = ref.object;
  while (object.type === "tag") {
    object = (await github.rest.git.getTag({ ...repo, tag_sha: object.sha })).data.object;
  }
  if (object.sha !== sha) throw new Error("Release tag does not match the tested commit.");
  const release = await releaseForTag(github, repo, tag);
  if (!release) throw new Error("The reserved draft release is missing.");
  if (!release.draft) return;
  // Generate defaults once; edits made in GitHub's draft editor survive publish.
  const notes = needsNotes(release.body) ? await commitNotes(github, repo, tag, sha) : release.body;
  const imageBase = `ghcr.io/${repo.owner}/${repo.repo}`.toLowerCase();
  const images = ["api", "web", "ocr"].map((image) => `- \`${imageBase}-${image}:${tag}\``);
  const releases = await github.paginate(github.rest.repos.listReleases, { ...repo, per_page: 100 });
  const newer = releases.some((item) => !item.draft && !item.prerelease &&
    version(item.tag_name) > version(tag));
  await github.rest.repos.updateRelease({ ...repo, release_id: release.id,
    name: `GovCopilot V${version(tag)}`, draft: false, prerelease: false,
    make_latest: newer ? "false" : "true",
    body: `${notes}\n\n### Container images (linux/amd64)\n\n${images.join("\n")}\n\n` +
      `Images also carry \`sha-${sha}\` tags, provenance and SBOM attestations.\n\n` +
      `Commit: ${sha}\nCI: ${ciUrl}` });
  core.info(`Published GovCopilot V${version(tag)} (${tag}).`);
}

module.exports = { prepare, publish };
