from types import SimpleNamespace
from unittest.mock import call, mock_open, patch

import pytest
from apply_pre_commit.git_utils import (
    clone_repository,
    get_repositories_to_process,
    get_repository_information,
    list_repositories_with_topic,
    push_and_create_pull_request,
    run_gh_command,
)


def test_run_gh_command() -> None:
    # Given
    command = ["some", "command"]

    # When
    with patch("apply_pre_commit.git_utils.subprocess.run") as mock_subprocess_run:
        result = run_gh_command(*command)
        mock_subprocess_run.assert_called_once_with(
            ["gh", "some", "command"],
            capture_output=True,
            text=True,
            check=True
        )

    # Then
    assert result is None


def test_run_gh_command_with_return() -> None:
    # Given
    command = ["some", "command"]

    # When
    with patch("apply_pre_commit.git_utils.subprocess.run") as mock_subprocess_run:
        mock_subprocess_run.return_value.stdout = '{"some-key": "some-value"}'
        result = run_gh_command(*command, return_json=True)
        mock_subprocess_run.assert_called_once_with(
            ["gh", "some", "command"],
            capture_output=True,
            text=True,
            check=True
        )

    # Then
    assert result == {"some-key": "some-value"}


def test_list_repositories_with_topic() -> None:
    # Given
    github_org = "some-org"
    topic = "some-topic"
    mock_response = {
        "items": [
            {
                "name": "some-repo",
                "default_branch": "main",
                "language": "Python",
            },
            {
                "name": "some-other-repo",
                "default_branch": "master",
                "language": "Scala",
            }
        ]
    }

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.return_value = mock_response
        actual_result = list_repositories_with_topic(github_org, topic)

        # Then
        expected_result = {
            "some-repo": {
                "default_branch": "main",
                "language": "Python",
            },
            "some-other-repo": {
                "default_branch": "master",
                "language": "Scala",
            },
        }
        mock_run_gh_command.assert_called_once_with(
            "api",
            "--paginate",
            "/search/repositories?q=org:some-org+topic:some-topic",
            return_json=True,
        )
        assert actual_result == expected_result


def test_list_repositories_with_topic_and_unsupported_language() -> None:
    # Given
    github_org = "some-org"
    topic = "some-topic"
    mock_response = {
        "items": [
            {
                "name": "some-repo",
                "default_branch": "main",
                "language": "Python",
            },
            {
                "name": "other-repo-with-disallowed-language",
                "default_branch": "main",
                "language": "Rust",
            }
        ]
    }

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.return_value = mock_response
        with pytest.raises(
            RuntimeError,
            match=(
                "Repository 'some-org/other-repo-with-disallowed-language' has unsupported language 'Rust'."
            ),
        ):
            list_repositories_with_topic(github_org, topic)

        # Then
        mock_run_gh_command.assert_called_once_with(
            "api",
            "--paginate",
            "/search/repositories?q=org:some-org+topic:some-topic",
            return_json=True,
        )


def test_get_repository_information() -> None:
    # Given
    github_org = "some-org"
    repository = "some-repo"
    mock_response = {
        "default_branch": "main",
        "language": "Scala",
    }

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.return_value = mock_response
        actual_result = get_repository_information(github_org, repository)

        # Then
        expected_result = {
            "default_branch": "main",
            "language": "Scala",
        }
        mock_run_gh_command.assert_called_once_with(
            "api",
            "/repos/some-org/some-repo",
            return_json=True,
        )
        assert actual_result == expected_result


def test_get_repository_information_with_disallowed_language() -> None:
    # Given
    github_org = "some-org"
    repository = "some-repo"
    mock_response = {
        "default_branch": "main",
        "language": "Rust",
    }

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.return_value = mock_response
        with pytest.raises(
            RuntimeError, match="Repository some-org/some-repo has unsupported language Rust."
        ):
            get_repository_information(github_org, repository)

        # Then
        mock_run_gh_command.assert_called_once_with(
            "api",
            "/repos/some-org/some-repo",
            return_json=True,
        )


def test_get_repositories_to_process_with_repositories() -> None:
    # Given
    gitub_org = "some-org"
    repositories = "some-repo,another-repo"
    mock_responses = [
        {
            "default_branch": "main",
            "language": "Python",
        },
        {
            "default_branch": "master",
            "language": "Scala",
        },
    ]

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.side_effect = mock_responses
        actual_result = get_repositories_to_process(gitub_org, repositories=repositories)

        # Then
        gh_expected_calls = [
            call(
                "api",
                "/repos/some-org/some-repo",
                return_json=True,
            ),
            call(
                "api",
                "/repos/some-org/another-repo",
                return_json=True,
            ),
        ]
        assert mock_run_gh_command.call_args_list == gh_expected_calls

        expected_result = {
            "some-repo": {
                "default_branch": "main",
                "language": "Python",
            },
            "another-repo": {
                "default_branch": "master",
                "language": "Scala",
            },
        }
        assert actual_result == expected_result


def test_get_repositories_to_process_with_repository_topic() -> None:
    # Given
    github_org = "some-org"
    repository_topic = "some-topic"
    mock_response = {
        "items": [
            {
                "name": "some-repo",
                "default_branch": "main",
                "language": "Python",
            },
            {
                "name": "some-other-repo",
                "default_branch": "master",
                "language": "Scala",
            }
        ]
    }

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.return_value = mock_response
        actual_result = get_repositories_to_process(github_org, repository_topic=repository_topic)

        # Then
        mock_run_gh_command.assert_called_once_with(
            "api",
            "--paginate",
            "/search/repositories?q=org:some-org+topic:some-topic",
            return_json=True,
        )

        expected_result = {
            "some-repo": {
                "default_branch": "main",
                "language": "Python",
            },
            "some-other-repo": {
                "default_branch": "master",
                "language": "Scala",
            },
        }
        assert actual_result == expected_result


def test_get_repositories_to_process_with_repository_topic_and_disallowed_language() -> None:
    # Given
    github_org = "some-org"
    repository_topic = "some-topic"
    mock_response = {
        "items": [
            {
                "name": "some-repo",
                "default_branch": "main",
                "language": "Python",
            },
            {
                "name": "other-repo-with-disallowed-language",
                "default_branch": "main",
                "language": "Rust",
            }
        ]
    }

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.return_value = mock_response
        with pytest.raises(
            RuntimeError,
            match=(
                "Repository 'some-org/other-repo-with-disallowed-language' has unsupported language 'Rust'."
            ),
        ):
            get_repositories_to_process(github_org, repository_topic=repository_topic)

            # Then
            mock_run_gh_command.assert_called_once_with(
                "api",
                "--paginate",
                "/search/repositories?q=org:some-org+topic:some-topic",
                return_json=True,
            )


def test_get_repositories_to_process_with_invalid_arguments() -> None:
    # Given
    github_org = "some-org"

    # When
    with pytest.raises(
        RuntimeError,
        match="At least one of 'repositories' or 'repository-topic' must be provided."
    ):
        get_repositories_to_process(github_org)


def test_get_repositories_to_process_with_repositories_and_repository_topic() -> None:
    # Here, 'repositories' argument takes precedence over 'repository_topic' argument
    # Given
    github_org = "some-org"
    repositories = "some-repo,another-repo"
    repository_topic = "some-topic"
    mock_responses = [
        {
            "default_branch": "main",
            "language": "Python",
        },
        {
            "default_branch": "master",
            "language": "Scala",
        },
    ]

    # When
    with patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command:
        mock_run_gh_command.side_effect = mock_responses
        actual_result = get_repositories_to_process(
            github_org,
            repositories=repositories,
            repository_topic=repository_topic,
        )

        # Then
        gh_expected_calls = [
            call(
                "api",
                "/repos/some-org/some-repo",
                return_json=True,
            ),
            call(
                "api",
                "/repos/some-org/another-repo",
                return_json=True,
            ),
        ]
        assert mock_run_gh_command.call_args_list == gh_expected_calls

        expected_result = {
            "some-repo": {
                "default_branch": "main",
                "language": "Python",
            },
            "another-repo": {
                "default_branch": "master",
                "language": "Scala",
            },
        }
        assert actual_result == expected_result


def test_clone_repository():
    # Given
    fq_repository_name = "some-org/some-repo"
    target_path = "/some/path"

    # When
    with (
        patch("apply_pre_commit.git_utils.shutil.rmtree") as mock_rmtree,
        patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command,
    ):
        clone_repository(fq_repository_name, target_path)

        # Then
        mock_rmtree.assert_called_once_with(target_path, ignore_errors=True)
        mock_run_gh_command.assert_called_once_with(
            "repo", "clone", fq_repository_name, target_path
        )


def test_push_and_create_pull_request() -> None:
    # Given
    gh_token = "some-gh-token"
    fq_repository_name = "some-org/some-repo"
    cloned_repository_path = "/some/path"
    target_branch_name = "some-target-branch"
    default_branch = "some-default-branch"
    commit_prefix = "Some commit prefix"

    # When
    with (
        patch("apply_pre_commit.git_utils._commit_working_tree_via_api") as mock_commit_working_tree_via_api,
        patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command,
    ):
        mock_commit_working_tree_via_api.return_value = True
        push_and_create_pull_request(
            gh_token,
            fq_repository_name,
            cloned_repository_path,
            target_branch_name,
            default_branch,
            commit_prefix,
        )

        # Then
        mock_commit_working_tree_via_api.assert_called_once_with(
            "some-gh-token",
            "some-org/some-repo",
            "/some/path",
            "some-target-branch",
            "some-default-branch",
            "Some commit prefix | Update pre-commit configuration and test workflow",
        )
        mock_run_gh_command.assert_called_once_with(
            "pr",
            "create",
            "--repo", "some-org/some-repo",
            "--head", "some-target-branch",
            "--base", "some-default-branch",
            "--title", "Some commit prefix | Update pre-commit configuration and test workflow",
            "--body", "This PR updates the pre-commit configuration and test workflow and runs the new pre-commit.",
        )


def test_push_and_create_pull_request_with_no_changes() -> None:
    # Given
    gh_token = "some-gh-token"
    fq_repository_name = "some-org/some-repo"
    cloned_repository_path = "/some/path"
    target_branch_name = "some-target-branch"
    default_branch = "some-default-branch"
    commit_prefix = "Some commit prefix"

    # When
    with (
        patch("apply_pre_commit.git_utils._commit_working_tree_via_api") as mock_commit_working_tree_via_api,
        patch("apply_pre_commit.git_utils.run_gh_command") as mock_run_gh_command,
    ):
        mock_commit_working_tree_via_api.return_value = False
        push_and_create_pull_request(
            gh_token,
            fq_repository_name,
            cloned_repository_path,
            target_branch_name,
            default_branch,
            commit_prefix,
        )

        # Then
        mock_commit_working_tree_via_api.assert_called_once()
        mock_run_gh_command.assert_not_called()


def test_run_git_read_command_filters_empty_lines() -> None:
    with patch("apply_pre_commit.git_utils.subprocess.run") as mock_run:
        mock_run.return_value.stdout = "A\n\nB\n"
        import apply_pre_commit.git_utils as git_utils

        result = git_utils._run_git_read_command("diff", "--name-status", path="/repo")

        assert result == ["A", "B"]
        mock_run.assert_called_once_with(
            ["git", "diff", "--name-status"],
            check=True,
            capture_output=True,
            text=True,
            cwd="/repo",
        )


def test_get_working_tree_changes_handles_rename_delete_and_untracked() -> None:
    import apply_pre_commit.git_utils as git_utils

    with patch("apply_pre_commit.git_utils._run_git_read_command") as mock_read:
        mock_read.side_effect = [
            ["R100\told.py\trenamed.py", "D\tremoved.py", "M\tchanged.py"],
            ["M\tstaged.py"],
            ["new.py", "removed.py"],
        ]

        files_to_upload, files_to_delete = git_utils._get_working_tree_changes("/repo")

        assert files_to_delete == {"old.py", "removed.py"}
        assert files_to_upload == {"renamed.py", "changed.py", "staged.py", "new.py"}


def test_get_ref_sha_success() -> None:
    import apply_pre_commit.git_utils as git_utils

    with patch("apply_pre_commit.git_utils.github_request") as mock_request:
        mock_request.return_value = {"object": {"sha": "abc123"}}
        assert git_utils._get_ref_sha("some-org/some-repo", "heads/main", "token") == "abc123"


def test_get_ref_sha_not_found() -> None:
    import apply_pre_commit.git_utils as git_utils

    with patch("apply_pre_commit.git_utils.github_request") as mock_request:
        mock_request.return_value = None
        with pytest.raises(RuntimeError, match="Git ref 'heads/main' was not found"):
            git_utils._get_ref_sha("some-org/some-repo", "heads/main", "token")


def test_create_or_update_target_branch_updates_existing_ref() -> None:
    import apply_pre_commit.git_utils as git_utils

    with (
        patch("apply_pre_commit.git_utils._create_ref") as mock_create_ref,
        patch("apply_pre_commit.git_utils._update_ref") as mock_update_ref,
    ):
        mock_create_ref.side_effect = RuntimeError("Reference already exists")

        git_utils._create_or_update_target_branch(
            "some-org/some-repo",
            "branch-name",
            "base-sha",
            "token",
        )

        mock_update_ref.assert_called_once_with(
            "some-org/some-repo",
            "heads/branch-name",
            "base-sha",
            "token",
            force=True,
        )


def test_commit_working_tree_via_api_returns_false_when_no_changes() -> None:
    import apply_pre_commit.git_utils as git_utils

    with patch("apply_pre_commit.git_utils._get_working_tree_changes") as mock_changes:
        mock_changes.return_value = (set(), set())

        result = git_utils._commit_working_tree_via_api(
            "token",
            "some-org/some-repo",
            "/repo",
            "branch",
            "main",
            "message",
        )

        assert result is False


def test_commit_working_tree_via_api_commits_changes() -> None:
    import apply_pre_commit.git_utils as git_utils

    with (
        patch("apply_pre_commit.git_utils._get_working_tree_changes") as mock_changes,
        patch("apply_pre_commit.git_utils._get_ref_sha") as mock_get_ref_sha,
        patch("apply_pre_commit.git_utils._create_or_update_target_branch") as mock_upsert_branch,
        patch("apply_pre_commit.git_utils._get_commit_tree_sha") as mock_get_tree_sha,
        patch("apply_pre_commit.git_utils.open", mock_open(read_data=b"hello"), create=True),
        patch("apply_pre_commit.git_utils._create_blob") as mock_create_blob,
        patch("apply_pre_commit.git_utils.os.stat") as mock_stat,
        patch("apply_pre_commit.git_utils._create_tree") as mock_create_tree,
        patch("apply_pre_commit.git_utils._create_commit") as mock_create_commit,
        patch("apply_pre_commit.git_utils._update_ref") as mock_update_ref,
    ):
        mock_changes.return_value = ({"src/a.py"}, {"old.py"})
        mock_get_ref_sha.side_effect = ["default-sha", "target-sha"]
        mock_get_tree_sha.return_value = "target-tree-sha"
        mock_create_blob.return_value = "blob-sha"
        mock_stat.return_value = SimpleNamespace(st_mode=0o100755)
        mock_create_tree.return_value = "new-tree-sha"
        mock_create_commit.return_value = "new-commit-sha"

        result = git_utils._commit_working_tree_via_api(
            "token",
            "some-org/some-repo",
            "/repo",
            "feature-branch",
            "main",
            "commit message",
        )

        assert result is True
        mock_upsert_branch.assert_called_once_with(
            "some-org/some-repo",
            "feature-branch",
            "default-sha",
            "token",
        )

        tree_entries = mock_create_tree.call_args.args[3]
        assert {
            "path": "src/a.py",
            "mode": "100755",
            "type": "blob",
            "sha": "blob-sha",
        } in tree_entries
        assert {
            "path": "old.py",
            "mode": "100644",
            "type": "blob",
            "sha": None,
        } in tree_entries

        mock_update_ref.assert_called_once_with(
            "some-org/some-repo",
            "heads/feature-branch",
            "new-commit-sha",
            "token",
            force=True,
        )
