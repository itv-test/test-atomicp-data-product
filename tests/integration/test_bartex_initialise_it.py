import os
import yaml
from jinja2 import Environment
from pathlib import Path

from initialise import onboard


def assert_unrendered_root_dir(repo_path: str):
    unrendered_dir = [item for item in os.listdir(repo_path)]

    expected_list = [
        ".github",
        ".pre-commit-config.yaml",
        "CONTRIBUTING.md",
        "data-transformation",
        "infrastructure",
        "orchestration",
        "README.md",
    ]

    assert sorted(unrendered_dir) == sorted(expected_list)


def assert_rendered_root_dir(repo_path: str):
    unrendered_dir = [item for item in os.listdir(repo_path)]

    expected_list = [
        ".github",
        ".gitignore",
        ".pre-commit-config.yaml",
        "CONTRIBUTING.md",
        "data-transformation",
        "infrastructure",
        "orchestration",
        "README.md",
    ]

    assert sorted(unrendered_dir) == sorted(expected_list)


def test_onboard(tmp_path: Path):
    new_repo_path = f"{tmp_path}/new_repo"
    platform = "bartex"
    domain = "crash"
    data_product_name_kebab_case = "test-data-product"
    data_product_name_snake_case = "test_data_product"
    data_product_owner = "some-owner@itv.com"
    data_custodian = "some-owner@itv.com"
    technical_owner = "some-team@itv.com"
    github_dp_team = "marketing_data_team"

    jinja_environment = Environment()
    jinja_environment.globals = {
        "platform": platform,
        "domain": domain,
        "data_product_name_kebab_case": data_product_name_kebab_case,
        "data_product_name_snake_case": data_product_name_snake_case,
        "data_product_owner": data_product_owner,
        "data_custodian": data_custodian,
        "technical_owner": technical_owner,
        "github_dp_team": github_dp_team,
        "codeowner": github_dp_team,
    }

    jinja_environment = onboard(
        platform,
        domain,
        data_product_name_kebab_case,
        data_product_owner,
        data_custodian,
        technical_owner,
        github_dp_team,
        new_repo_path,
    )

    print(f"Jinja environment variables: {jinja_environment.globals}")

    # Make sure globals contain the necessary values
    assert "data_product_name_kebab_case" in jinja_environment.globals
    assert "data_product_name_snake_case" in jinja_environment.globals

    print(f"Jinja environment variables: {jinja_environment.globals}")

    print("Contents of temporary directory:", os.listdir(new_repo_path))

    rendered_environment = jinja_environment.globals

    assert_rendered_root_dir(new_repo_path)

    expected_environment_vars = {
        "platform": "bartex",
        "domain": "crash",
        "data_product_name_kebab_case": "test-data-product",
        "data_product_name_snake_case": "test_data_product",
        "data_product_owner": "some-owner@itv.com",
        "data_custodian": "some-owner@itv.com",
        "technical_owner": "some-team@itv.com",
        "github_dp_team": "marketing_data_team",
        "language": "python",
        "has_machine_learning": False,
        "has_flex": False,
        "set_type_in_infra_checks": False,
        "codeowner": "marketing_data_team",
    }
    assert (
        rendered_environment == expected_environment_vars
    ), "Rendered jinja environment does not match expected environment variables"

    # full recursive list
    rendered_template_recursive = [
        os.path.join(dir_path, f)
        for dir_path, _, file_name in os.walk(os.path.expanduser(new_repo_path))
        for f in file_name
    ]

    # Check for any missed unrendered files
    actual_unrendered_templates = list(
        filter(
            lambda x: x.endswith(".jinja"),
            rendered_template_recursive,
        )
    )
    assert (
        len(actual_unrendered_templates) == 0
    ), "Rendered template does not match expected template"

    # Check whitespacing is correct in rendered 'test.yml' GitHub Actions workflow
    with open(
        os.path.join(new_repo_path, ".github", "workflows", "test.yml"), "r"
    ) as file:
        rendered_test_workflow_raw = file.read()

    # The below is a list of tuples containing expected snippets of rendered 'test.yml' with expected spacing and the
    # corresponding key path in the YAML structure
    expected_spacing_assertions = [
        (
            (
                "jobs: # top-level, required\n"
                "  check-completion: # job name\n"
            ),
            ["jobs"],
        ),
        (
            (
                "  check-completion: # job name\n"
                "      runs-on: ubuntu-latest\n"
            ),
            ["jobs", "check-completion"],
        ),
        (
            (
                "      runs-on: ubuntu-latest\n"
                "      steps:\n"
            ),
            ["jobs", "check-completion", "runs-on"],
        ),
        (
            (
                "      steps:\n"
                "          - name: Mark checks complete\n"
            ),
            ["jobs", "check-completion", "steps"],
        ),
    ]
    for expected_snippet, key_path in expected_spacing_assertions:
        assert expected_snippet in rendered_test_workflow_raw, (
            f"Spacing in 'test.yml' is incorrect after key "
            f"'{' → '.join(key_path)}'."
        )

    # Check that Machine Learning keys are not present in 'test.yml' for non-Machine Learning project
    rendered_test_workflow_yaml = yaml.safe_load(rendered_test_workflow_raw)
    exception_msg = "Machine Learning keys should not be present in 'test.yml' for a non-Machine Learning project."
    rendered_test_workflow_yaml = yaml.safe_load(rendered_test_workflow_raw)

    # Ensure only the expected job exists
    assert "check-completion" in rendered_test_workflow_yaml["jobs"], (
        "check-completion job must exist in test.yml"
    )

    # Check Machine Learning jobs are absent
    exception_msg = "Machine Learning keys should not be present in 'test.yml' for a non-Machine Learning project."
    assert "machine-learning-validation" not in rendered_test_workflow_yaml["jobs"], exception_msg
    assert "machine-learning" not in rendered_test_workflow_raw, exception_msg

    # Check Flex jobs are absent
    exception_msg = "Flex keys should not be present in 'test.yml' for a non-Flex project."
    assert "flex-validation" not in rendered_test_workflow_yaml["jobs"], exception_msg
    assert "flex" not in rendered_test_workflow_raw, exception_msg

    # Check Scala dependencies are not referenced
    assert "sbt" not in rendered_test_workflow_raw, (
        "Scala dependencies should not be included in 'test.yml' for a Python project."
    )

    # Check Scala hooks are not in pre-commit config
    with open(os.path.join(new_repo_path, ".pre-commit-config.yaml"), "r") as file:
        pre_commit_config_yaml = yaml.safe_load(file.read())

    assert not any(
        repo["repo"] == "https://github.com/softwaremill/scala-pre-commit-hooks"
        for repo in pre_commit_config_yaml["repos"]
    ), "Scala-specific hooks should not be included in '.pre-commit-config.yaml' for a Python project."

    # Check that CODEOWNERS contains the correct approver
    with open(
        os.path.join(new_repo_path, ".github", "CODEOWNERS"), "r"
    ) as file:
        codeowners_content = file.read()
    assert (
        "ITV/marketing_data_team" in codeowners_content
    ), "CODEOWNERS file does not contain the correct approver"
