import yaml
from jinja2 import Environment, FileSystemLoader
from pathlib import Path
from typing import Any


TEMPLATE_PATH = Path(__file__).parent.parent / "template" / ".github" / "workflows"
TEMPLATE_FILE = "test.yml.jinja"


def common_assertions(
    rendered_template_yaml: Any,
    expected_language: str,
    expect_machine_learning: bool,
    expect_flex: bool,
    expect_type_in_infra_checks: bool,
):
    # Check Machine Learning keys in 'test.yml'
    exception_msg = (
        f"Machine Learning keys should {'' if expect_machine_learning else 'not'} be present in 'test.yml' "
        f"for a {'' if expect_machine_learning else 'non-'}Machine Learning project."
    )
    assert expect_machine_learning == ("machine-learning" in rendered_template_yaml["jobs"]["file-changes"]["outputs"]), exception_msg
    assert expect_machine_learning == ("machine-learning" in rendered_template_yaml["jobs"]["file-changes"]["steps"][1]["with"]["filters"]), exception_msg
    assert expect_machine_learning == ("machine-learning-validation" in rendered_template_yaml["jobs"]), exception_msg
    assert expect_machine_learning == ("machine-learning-validation" in rendered_template_yaml["jobs"]["check-completion"]["needs"]), exception_msg
    assert expect_machine_learning == ("machine-learning-validation" in rendered_template_yaml["jobs"]["check-completion"]["if"]), exception_msg

    # Check Flex keys in 'test.yml'
    exception_msg = (
        f"Flex keys should {'' if expect_flex else 'not'} be present in 'test.yml' "
        f"for a {'' if expect_flex else 'non-'}Flex project."
    )
    assert expect_flex == ("flex" in rendered_template_yaml["jobs"]["file-changes"]["outputs"]), exception_msg
    assert expect_flex == ("flex" in rendered_template_yaml["jobs"]["file-changes"]["steps"][1]["with"]["filters"]), exception_msg
    assert expect_flex == ("flex-validation" in rendered_template_yaml["jobs"]), exception_msg
    assert expect_flex == ("flex-validation" in rendered_template_yaml["jobs"]["check-completion"]["needs"]), exception_msg
    assert expect_flex == ("flex-validation" in rendered_template_yaml["jobs"]["check-completion"]["if"]), exception_msg

    # Check Scala-specific dependencies are not included in 'test.yml' for a Python project
    exception_msg = (
        f"Scala depedencies should {'' if expected_language == 'scala' else 'not'} be present in 'test.yml' "
        f"for a {'Scala' if expected_language == 'scala' else 'Python'} project."
    )
    assert (expected_language == "scala") == ("sbt" in rendered_template_yaml["jobs"]["pre-commit-checks"]["with"]["additional-dependencies"]), exception_msg

    # Check data transformation validation job points to correct workflow in 'test.yml'
    assert rendered_template_yaml["jobs"]["data-transformation-validation"]["uses"] == (
        f"ITV/itv-data-actions/.github/workflows/dp_data_transformation_{'scala' if expected_language == 'scala' else 'py'}_test.yml@main"
    ), f"Data transformation job should point to {expected_language.capitalize()} workflow in 'test.yml'."

    # Check that type is passed correctly to the infra-checks job in 'test.yml'
    assert expect_type_in_infra_checks == ("type" in rendered_template_yaml["jobs"]["infra-checks"]["with"]), (
        f"Type should {'' if expect_type_in_infra_checks else 'not'} be passed to infra-checks in 'test.yml'."
    )


def test_default():
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {
        "language": "python",
        "has_machine_learning": False,
        "has_flex": False,
    }
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Check whitespacing is correct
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
        assert expected_snippet in rendered_template, (
            f"Spacing in 'test.yml' is incorrect around key "
            f"'{' → '.join(key_path)}'."
        )

    # Make common assertions
    rendered_template_yaml = yaml.safe_load(rendered_template)
    common_assertions(
        rendered_template_yaml,
        expected_language="python",
        expect_machine_learning=False,
        expect_flex=False,
        expect_type_in_infra_checks=False,
    )


def test_scala():
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {
        "language": "scala",
        "has_machine_learning": False,
        "has_flex": False,
    }
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Check whitespacing is correct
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
        assert expected_snippet in rendered_template, (
            f"Spacing in 'test.yml' is incorrect around key "
            f"'{' → '.join(key_path)}'."
        )

    # Make common assertions
    rendered_template_yaml = yaml.safe_load(rendered_template)
    common_assertions(
        rendered_template_yaml,
        expected_language="scala",
        expect_machine_learning=False,
        expect_flex=False,
        expect_type_in_infra_checks=False,
    )


def test_machine_learning():
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {
        "language": "python",
        "has_machine_learning": True,
        "has_flex": False,
    }
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Check whitespacing is correct
    #   The below is a list of tuples containing expected snippets of rendered 'test.yml' with expected spacing and the
    #   corresponding key path in the YAML structure
    expected_spacing_assertions = [
        (
            (
                "      data-transformation: ${{ steps.changes.outputs.data-transformation }}\n"
                "      machine-learning: ${{ steps.changes.outputs.machine-learning }}\n"
                "    steps:\n"
            ),
            ["jobs", "file-changes", "outputs"],
        ),
        (
            (
                "              - data-transformation/**\n"
                "            machine-learning:\n"
                "              - machine-learning/**\n"
                "\n"
                "  pre-commit-checks:\n"
            ),
            ["jobs", "file-changes"],
        ),
        (
            (
                "      contents: read\n"
                "\n"
                "  machine-learning-validation:\n"
            ),
            ["jobs", "machine-learning-validation"],
        ),
        (
            (
                "    secrets: inherit #pragma: allowlist secret\n"
                "\n"
                "  # This should be the only required PR check\n"
            ),
            ["jobs", "check-completion"],
        ),
    ]
    for expected_snippet, key_path in expected_spacing_assertions:
        assert expected_snippet in rendered_template, (
            f"Spacing in 'test.yml' is incorrect around key "
            f"'{' → '.join(key_path)}'."
        )

    # Make common assertions
    rendered_template_yaml = yaml.safe_load(rendered_template)
    common_assertions(
        rendered_template_yaml,
        expected_language="python",
        expect_machine_learning=True,
        expect_flex=False,
        expect_type_in_infra_checks=False,
    )


def test_flex():
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {
        "language": "python",
        "has_machine_learning": False,
        "has_flex": True,
    }
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Check whitespacing is correct
    #   The below is a list of tuples containing expected snippets of rendered 'test.yml' with expected spacing and the
    #   corresponding key path in the YAML structure
    expected_spacing_assertions = [
        (
            (
                "      data-transformation: ${{ steps.changes.outputs.data-transformation }}\n"
                "      flex: ${{ steps.changes.outputs.flex }}\n"
                "    steps:\n"
            ),
            ["jobs", "file-changes", "outputs"],
        ),
        (
            (
                "              - data-transformation/**\n"
                "            flex:\n"
                "              - flex/**\n"
                "\n"
                "  pre-commit-checks:\n"
            ),
            ["jobs", "file-changes"],
        ),
        (
            (
                "      contents: read\n"
                "\n"
                "  flex-validation:\n"
            ),
            ["jobs", "flex-validation"],
        ),
        (
            (
                "      contents: read\n"
                "\n"
                "  # This should be the only required PR check\n"
            ),
            ["jobs", "check-completion"],
        ),
    ]
    for expected_snippet, key_path in expected_spacing_assertions:
        assert expected_snippet in rendered_template, (
            f"Spacing in 'test.yml' is incorrect around key "
            f"'{' → '.join(key_path)}'."
        )

    # Make common assertions
    rendered_template_yaml = yaml.safe_load(rendered_template)
    common_assertions(
        rendered_template_yaml,
        expected_language="python",
        expect_machine_learning=False,
        expect_flex=True,
        expect_type_in_infra_checks=False,
    )


def test_machine_learning_and_flex():
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {
        "language": "python",
        "has_machine_learning": True,
        "has_flex": True,
    }
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Check whitespacing is correct
    #   The below is a list of tuples containing expected snippets of rendered 'test.yml' with expected spacing and the
    #   corresponding key path in the YAML structure
    expected_spacing_assertions = [
        (
            (
                "      data-transformation: ${{ steps.changes.outputs.data-transformation }}\n"
                "      machine-learning: ${{ steps.changes.outputs.machine-learning }}\n"
                "      flex: ${{ steps.changes.outputs.flex }}\n"
                "    steps:\n"
            ),
            ["jobs", "file-changes", "outputs"],
        ),
        (
            (
                "              - data-transformation/**\n"
                "            machine-learning:\n"
                "              - machine-learning/**\n"
                "            flex:\n"
                "              - flex/**\n"
                "\n"
                "  pre-commit-checks:\n"
            ),
            ["jobs", "file-changes"],
        ),
        (
            (
                "      contents: read\n"
                "\n"
                "  machine-learning-validation:\n"
            ),
            ["jobs", "machine-learning-validation"],
        ),
        (
            (
                "    secrets: inherit #pragma: allowlist secret\n"
                "\n"
                "  flex-validation:\n"
            ),
            ["jobs", "flex-validation"],
        ),
        (
            (
                "      contents: read\n"
                "\n"
                "  # This should be the only required PR check\n"
            ),
            ["jobs", "check-completion"],
        ),
    ]
    for expected_snippet, key_path in expected_spacing_assertions:
        assert expected_snippet in rendered_template, (
            f"Spacing in 'test.yml' is incorrect around key "
            f"'{' → '.join(key_path)}'."
        )

    # Make common assertions
    rendered_template_yaml = yaml.safe_load(rendered_template)
    common_assertions(
        rendered_template_yaml,
        expected_language="python",
        expect_machine_learning=True,
        expect_flex=True,
        expect_type_in_infra_checks=False,
    )


def test_set_type_in_infra_checks():
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {
        "language": "python",
        "has_machine_learning": False,
        "has_flex": False,
        "set_type_in_infra_checks": True,
    }
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Make common assertions
    rendered_template_yaml = yaml.safe_load(rendered_template)
    common_assertions(
        rendered_template_yaml,
        expected_language="python",
        expect_machine_learning=False,
        expect_flex=False,
        expect_type_in_infra_checks=True,
    )
