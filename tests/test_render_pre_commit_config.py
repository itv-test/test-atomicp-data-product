import yaml
from jinja2 import Environment, FileSystemLoader
from pathlib import Path


TEMPLATE_PATH = Path(__file__).parent.parent / "template"
TEMPLATE_FILE = ".pre-commit-config.yaml.jinja"


def test_python():
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {"language": "python"}
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Check that Scala-specific hooks are not included in '.pre-commit-config.yaml' for a Python project
    rendered_template_yaml = yaml.safe_load(rendered_template)
    assert rendered_template_yaml["repos"][4]["repo"] != "https://github.com/softwaremill/scala-pre-commit-hooks", (
        "Scala-specific hooks should not be included in '.pre-commit-config.yaml' for a Python project."
    )


def test_scala(
    tmp_path: Path,
):
    # Given
    jinja_environment = Environment(loader=FileSystemLoader(TEMPLATE_PATH))
    jinja_environment.globals = {"language": "scala"}
    template = jinja_environment.get_template(TEMPLATE_FILE)

    # When
    rendered_template = template.render()

    # Then
    # Check that Scala-specific hooks should be included in '.pre-commit-config.yaml' for a Python project
    rendered_template_yaml = yaml.safe_load(rendered_template)
    assert rendered_template_yaml["repos"][4]["repo"] == "https://github.com/softwaremill/scala-pre-commit-hooks", (
        "Scala-specific hooks should not be included in '.pre-commit-config.yaml' for a Python project."
    )
