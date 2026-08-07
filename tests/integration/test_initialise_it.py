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
    platform = "cortex"
    domain = "marketing"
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
        "platform": "cortex",
        "domain": "marketing",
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
                "      data-transformation: ${{ steps.changes.outputs.data-transformation }}"
                "\n    steps:\n"
            ),
            ["jobs", "file-changes", "outputs"],
        ),
        (
            (
                "              - data-transformation/**\n"
                "\n"
                "  pre-commit-checks:\n"
            ),
            ["jobs", "file-changes"],
        ),
        (
            (
                "      contents: read\n"
                "\n"
                "  # This should be the only required PR check\n"
            ),
            ["jobs", "data-transformation-validation"],
        ),
    ]
    for expected_snippet, key_path in expected_spacing_assertions:
        assert expected_snippet in rendered_test_workflow_raw, (
            f"Spacing in 'test.yml' is incorrect after key "
            f"'{' → '.join(key_path)}'."
        )

    # Check that Machine Learning keys are not present in 'test.yml' for non-Machine Learning project
    rendererd_test_workflow_yaml = yaml.safe_load(rendered_test_workflow_raw)
    exception_msg = "Machine Learning keys should not be present in 'test.yml' for a non-Machine Learning project."
    assert "machine-learning" not in rendererd_test_workflow_yaml["jobs"]["file-changes"]["outputs"], exception_msg
    assert "machine-learning" not in rendererd_test_workflow_yaml["jobs"]["file-changes"]["steps"][1]["with"]["filters"], exception_msg
    assert "machine-learning-validation" not in rendererd_test_workflow_yaml["jobs"], exception_msg
    assert "machine-learning-validation" not in rendererd_test_workflow_yaml["jobs"]["check-completion"]["needs"], exception_msg
    assert "machine-learning-validation" not in rendererd_test_workflow_yaml["jobs"]["check-completion"]["if"], exception_msg

    # Check that Flex keys are not present in 'test.yml' for non-Flex project
    exception_msg = "Flex keys should not be present in 'test.yml' for a non-Flex project."
    assert "flex" not in rendererd_test_workflow_yaml["jobs"]["file-changes"]["outputs"], exception_msg
    assert "flex" not in rendererd_test_workflow_yaml["jobs"]["file-changes"]["steps"][1]["with"]["filters"], exception_msg
    assert "flex-validation" not in rendererd_test_workflow_yaml["jobs"], exception_msg
    assert "flex-validation" not in rendererd_test_workflow_yaml["jobs"]["check-completion"]["needs"], exception_msg
    assert "flex-validation" not in rendererd_test_workflow_yaml["jobs"]["check-completion"]["if"], exception_msg

    # Check Scala-specific dependencies are not included in 'test.yml' for a Python project
    assert "sbt" not in rendererd_test_workflow_yaml["jobs"]["pre-commit-checks"]["with"]["additional-dependencies"], (
        "Scala dependencies should not be included in 'test.yml' for a Python project."
    )

    # Check data transformation validation job points to Python workflow in 'test.yml'
    assert rendererd_test_workflow_yaml["jobs"]["data-transformation-validation"]["uses"] == (
        "ITV/itv-data-actions/.github/workflows/dp_data_transformation_py_test.yml@main"
    ), "Data transformation job should point to Python workflow in 'test.yml'."

    # Check that Scala-specific hooks are not included in '.pre-commit-config.yaml' for a Python project
    with open(
        os.path.join(new_repo_path, ".pre-commit-config.yaml"), "r"
    ) as file:
        pre_commit_config_yaml = yaml.safe_load(file.read())
    assert pre_commit_config_yaml["repos"][4]["repo"] != "https://github.com/softwaremill/scala-pre-commit-hooks", (
        "Scala-specific hooks should not be included in '.pre-commit-config.yaml' for a Python project."
    )

    # Check that type is not being passed to the infra-checks job in 'test.yml'
    assert "type" not in rendererd_test_workflow_yaml["jobs"]["infra-checks"]["with"], (
        "Type should not be set in infra-checks job in 'test.yml' when set_type_in_infra_checks is False."
    )

    # Check that CODEOWNERS contains the correct approver
    with open(
        os.path.join(new_repo_path, ".github", "CODEOWNERS"), "r"
    ) as file:
        codeowners_content = file.read()
    assert (
        "ITV/marketing_data_team" in codeowners_content
    ), "CODEOWNERS file does not contain the correct approver"


def test_onboard_contentenrich_has_correct_codeowners(tmp_path: Path):
    new_repo_path = f"{tmp_path}/new_repo"
    platform = "cortex"
    domain = "contentenrich"
    data_product_name_kebab_case = "test-data-product"
    data_product_name_snake_case = "test_data_product"
    data_product_owner = "some-owner@itv.com"
    data_custodian = "some-owner@itv.com"
    technical_owner = "some-team@itv.com"
    github_dp_team = "insights-group-data-science"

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
    rendered_environment = jinja_environment.globals

    expected_environment_vars = {
        "platform": "cortex",
        "domain": "contentenrich",
        "data_product_name_kebab_case": "test-data-product",
        "data_product_name_snake_case": "test_data_product",
        "data_product_owner": "some-owner@itv.com",
        "data_custodian": "some-owner@itv.com",
        "technical_owner": "some-team@itv.com",
        "github_dp_team": "insights-group-data-science",
        "language": "python",
        "has_machine_learning": False,
        "has_flex": False,
        "set_type_in_infra_checks": False,
        "codeowner": "cde",
    }
    assert (
        rendered_environment == expected_environment_vars
    ), "Rendered jinja environment does not match expected environment variables"

    # Check that CODEOWNERS contains the correct approver
    with open(
        os.path.join(new_repo_path, ".github", "CODEOWNERS"), "r"
    ) as file:
        codeowners_content = file.read()
    assert (
        "ITV/cde" in codeowners_content
    ), "CODEOWNERS file does not contain the correct approver"
