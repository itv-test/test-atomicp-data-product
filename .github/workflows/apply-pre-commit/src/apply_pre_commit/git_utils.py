import base64
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import PurePosixPath
from typing import Any, Dict

ALLOWED_LANGUAGES = {"Python", "Scala"}


def run_gh_command(
    *args: str,
    return_json: bool = False,
) -> Any:
    """Run a gh CLI command and parse the JSON response."""
    result = subprocess.run(["gh", *args], capture_output=True, check=True, text=True)
    if return_json:
        return json.loads(result.stdout)


def list_repositories_with_topic(
    org: str,
    topic: str,
    allowed_languages: set = ALLOWED_LANGUAGES,
) -> Dict[str, str]:
    """List all repositories in the specified GitHub organization with the specified topic.
    Allowed languages are those supported by the pre-commit template."""
    response = run_gh_command(
        "api",
        "--paginate",
        f"/search/repositories?q=org:{org}+topic:{topic}",
        return_json=True,
    )

    repositories = {}
    for repo in response.get("items", []):
        if repo["language"] not in allowed_languages:
            raise RuntimeError(
                f"Repository '{org}/{repo['name']}' has unsupported language '{repo['language']}'."
            )
        else:
            repositories[repo["name"]] = {
                "default_branch": repo["default_branch"],
                "language": repo["language"],
            }

    return repositories


def get_repository_information(
    org: str,
    repo: str,
    allowed_languages: set = ALLOWED_LANGUAGES,
) -> Dict[str, Any]:
    """Get information about a specific repository."""
    response = run_gh_command("api", f"/repos/{org}/{repo}", return_json=True)

    if response["language"] not in allowed_languages:
        raise RuntimeError(
            f"Repository {org}/{repo} has unsupported language {response['language']}."
        )

    return {
        "default_branch": response["default_branch"],
        "language": response["language"],
    }


def get_repositories_to_process(
    github_org: str,
    repositories: str = None,
    repository_topic: str = None,
) -> Dict[str, str]:
    """Get the list of repositories to process based on the provided arguments."""
    if not (repositories or repository_topic):
        raise RuntimeError(
            "At least one of 'repositories' or 'repository-topic' must be provided."
        )

    if repositories:
        repositories_with_info = {
            repo_name: get_repository_information(github_org, repo_name)
            for repo_name in repositories.split(",")
        }
    else:
        repositories_with_info = list_repositories_with_topic(github_org, repository_topic)

    return repositories_with_info


def clone_repository(
    fq_repository_name: str,
    target_path: str,
) -> None:
    """Clone the specified repository to the target path."""
    shutil.rmtree(target_path, ignore_errors=True)
    run_gh_command("repo", "clone", fq_repository_name, target_path)


def github_request(
    method: str,
    path: str,
    token: str,
    payload: dict[str, Any] | None = None,
    allow_not_found: bool = False,
) -> dict[str, Any] | None:
    """Perform an authenticated GitHub API request."""
    url = f"https://api.github.com{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request) as response:
            response_body = response.read().decode("utf-8")
            return json.loads(response_body) if response_body else {}
    except urllib.error.HTTPError as error:
        if error.code == 404 and allow_not_found:
            return None
        response_body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API request failed ({error.code}): {response_body}") from error


def _split_repository_name(
    fq_repository_name: str,
) -> tuple[str, str]:
    owner, repo = fq_repository_name.split("/", maxsplit=1)
    return owner, repo


def _run_git_read_command(
    *args: str,
    path: str,
) -> list[str]:
    result = subprocess.run(
        ["git", *args],
        check=True,
        capture_output=True,
        text=True,
        cwd=path,
    )
    return [line for line in result.stdout.splitlines() if line]


def _get_working_tree_changes(
    path: str,
) -> tuple[set[str], set[str]]:
    files_to_upload: set[str] = set()
    files_to_delete: set[str] = set()

    changed_lines = _run_git_read_command("diff", "--name-status", path=path)
    changed_lines.extend(_run_git_read_command("diff", "--cached", "--name-status", path=path))
    for line in changed_lines:
        parts = line.split("\t")
        status = parts[0]
        if status.startswith("R"):
            files_to_delete.add(parts[1])
            files_to_upload.add(parts[2])
        elif status.startswith("D"):
            files_to_delete.add(parts[1])
        else:
            files_to_upload.add(parts[1])

    untracked_files = _run_git_read_command(
        "ls-files",
        "--others",
        "--exclude-standard",
        path=path,
    )
    files_to_upload.update(untracked_files)
    files_to_upload -= files_to_delete
    return files_to_upload, files_to_delete


def _get_ref_sha(
    fq_repository_name: str,
    ref: str,
    gh_token: str,
) -> str:
    owner, repo = _split_repository_name(fq_repository_name)
    encoded_ref = urllib.parse.quote(ref, safe="")
    response = github_request(
        "GET",
        f"/repos/{owner}/{repo}/git/ref/{encoded_ref}",
        gh_token,
    )
    if response is None:
        raise RuntimeError(f"Git ref '{ref}' was not found for repository '{fq_repository_name}'.")
    return response["object"]["sha"]


def _get_commit_tree_sha(
    fq_repository_name: str,
    commit_sha: str,
    gh_token: str,
) -> str:
    owner, repo = _split_repository_name(fq_repository_name)
    response = github_request(
        "GET",
        f"/repos/{owner}/{repo}/git/commits/{commit_sha}",
        gh_token,
    )
    if response is None:
        raise RuntimeError(
            f"Unable to read commit '{commit_sha}' for repository '{fq_repository_name}'."
        )
    return response["tree"]["sha"]


def _create_ref(
    fq_repository_name: str,
    ref: str,
    commit_sha: str,
    gh_token: str,
) -> None:
    owner, repo = _split_repository_name(fq_repository_name)
    github_request(
        "POST",
        f"/repos/{owner}/{repo}/git/refs",
        gh_token,
        payload={"ref": f"refs/{ref}", "sha": commit_sha},
    )


def _update_ref(
    fq_repository_name: str,
    ref: str,
    commit_sha: str,
    gh_token: str,
    force: bool,
) -> None:
    owner, repo = _split_repository_name(fq_repository_name)
    encoded_ref = urllib.parse.quote(ref, safe="")
    github_request(
        "PATCH",
        f"/repos/{owner}/{repo}/git/refs/{encoded_ref}",
        gh_token,
        payload={"sha": commit_sha, "force": force},
    )


def _create_blob(
    fq_repository_name: str,
    gh_token: str,
    content: bytes,
) -> str:
    owner, repo = _split_repository_name(fq_repository_name)
    response = github_request(
        "POST",
        f"/repos/{owner}/{repo}/git/blobs",
        gh_token,
        payload={"encoding": "base64", "content": base64.b64encode(content).decode("ascii")},
    )
    if response is None:
        raise RuntimeError(f"Unable to create blob for repository '{fq_repository_name}'.")
    return response["sha"]


def _create_tree(
    fq_repository_name: str,
    gh_token: str,
    base_tree_sha: str,
    tree_entries: list[dict[str, Any]],
) -> str:
    owner, repo = _split_repository_name(fq_repository_name)
    response = github_request(
        "POST",
        f"/repos/{owner}/{repo}/git/trees",
        gh_token,
        payload={"base_tree": base_tree_sha, "tree": tree_entries},
    )
    if response is None:
        raise RuntimeError(f"Unable to create tree for repository '{fq_repository_name}'.")
    return response["sha"]


def _create_commit(
    fq_repository_name: str,
    gh_token: str,
    commit_message: str,
    tree_sha: str,
    parent_commit_sha: str,
) -> str:
    owner, repo = _split_repository_name(fq_repository_name)
    response = github_request(
        "POST",
        f"/repos/{owner}/{repo}/git/commits",
        gh_token,
        payload={"message": commit_message, "tree": tree_sha, "parents": [parent_commit_sha]},
    )
    if response is None:
        raise RuntimeError(f"Unable to create commit for repository '{fq_repository_name}'.")
    return response["sha"]


def _to_tree_entry_path(path: str) -> str:
    return PurePosixPath(path).as_posix()


def _create_or_update_target_branch(
    fq_repository_name: str,
    target_branch_name: str,
    default_branch_commit_sha: str,
    gh_token: str,
) -> None:
    target_ref = f"heads/{target_branch_name}"
    try:
        _create_ref(fq_repository_name, target_ref, default_branch_commit_sha, gh_token)
    except RuntimeError as error:
        if "Reference already exists" not in str(error):
            raise
        _update_ref(
            fq_repository_name,
            target_ref,
            default_branch_commit_sha,
            gh_token,
            force=True,
        )


def _commit_working_tree_via_api(
    gh_token: str,
    fq_repository_name: str,
    repository_path: str,
    target_branch_name: str,
    default_branch: str,
    commit_message: str,
) -> bool:
    files_to_upload, files_to_delete = _get_working_tree_changes(repository_path)
    if not files_to_upload and not files_to_delete:
        return False

    default_branch_ref = f"heads/{default_branch}"
    target_branch_ref = f"heads/{target_branch_name}"
    default_branch_commit_sha = _get_ref_sha(fq_repository_name, default_branch_ref, gh_token)

    _create_or_update_target_branch(
        fq_repository_name,
        target_branch_name,
        default_branch_commit_sha,
        gh_token,
    )
    target_branch_commit_sha = _get_ref_sha(fq_repository_name, target_branch_ref, gh_token)
    target_branch_tree_sha = _get_commit_tree_sha(
        fq_repository_name,
        target_branch_commit_sha,
        gh_token,
    )

    tree_entries: list[dict[str, Any]] = []
    for relative_path in sorted(files_to_upload):
        absolute_path = os.path.join(repository_path, relative_path)
        with open(absolute_path, "rb") as file_handle:
            blob_sha = _create_blob(fq_repository_name, gh_token, file_handle.read())
        mode = "100755" if os.stat(absolute_path).st_mode & 0o111 else "100644"
        tree_entries.append(
            {
                "path": _to_tree_entry_path(relative_path),
                "mode": mode,
                "type": "blob",
                "sha": blob_sha,
            }
        )

    for relative_path in sorted(files_to_delete):
        tree_entries.append(
            {
                "path": _to_tree_entry_path(relative_path),
                "mode": "100644",
                "type": "blob",
                "sha": None,
            }
        )

    tree_sha = _create_tree(
        fq_repository_name,
        gh_token,
        target_branch_tree_sha,
        tree_entries,
    )
    commit_sha = _create_commit(
        fq_repository_name,
        gh_token,
        commit_message,
        tree_sha,
        target_branch_commit_sha,
    )
    _update_ref(fq_repository_name, target_branch_ref, commit_sha, gh_token, force=True)
    return True


def push_and_create_pull_request(
    gh_token: str,
    fq_repository_name: str,
    cloned_repository_path: str,
    target_branch_name: str,
    default_branch: str,
    commit_prefix: str,
) -> None:
    """Commit changes through the GitHub API and create a pull request."""
    commit_message = f"{commit_prefix} | Update pre-commit configuration and test workflow"
    has_changes = _commit_working_tree_via_api(
        gh_token,
        fq_repository_name,
        cloned_repository_path,
        target_branch_name,
        default_branch,
        commit_message,
    )
    if not has_changes:
        return

    pr_body = (
        "This PR updates the pre-commit configuration and test workflow and runs the new "
        "pre-commit."
    )
    run_gh_command(
        "pr",
        "create",
        "--repo", fq_repository_name,
        "--head", target_branch_name,
        "--base", default_branch,
        "--title", commit_message,
        "--body", pr_body,
    )
