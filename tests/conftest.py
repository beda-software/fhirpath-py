from pathlib import Path

import pytest
import yaml

from fhirpathpy import evaluate
from fhirpathpy.engine.nodes import FP_Type
from fhirpathpy.models import models
from tests.resources import resources


def pytest_collect_file(file_path: Path, parent):
    if file_path.suffix == ".yaml":
        return YamlFile.from_parent(parent, path=file_path)


class YamlFile(pytest.File):
    def collect(self):
        raw = yaml.safe_load(self.path.read_text())

        suites = raw["tests"]
        subject = raw["subject"] if "subject" in raw else None

        return self.collect_tests(suites, subject)

    def is_group(self, test):
        if not isinstance(test, dict):
            return False

        return any(key.startswith("group") for key in test.keys())

    def collect_tests(self, suites, subject, is_group_disabled=False):
        for suite in suites:
            current_group_disabled = is_group_disabled or suite.get("disable", False)
            if self.is_group(suite):
                name = next(iter(suite))
                tests = suite[name]
                for test in self.collect_tests(tests, subject, current_group_disabled):
                    yield test
            else:
                for test in self.collect_test(suite, subject, current_group_disabled):
                    yield test

    def collect_test(self, test, subject, is_group_disabled):
        name = test["desc"] if "desc" in test else ""
        is_disabled = (
            is_group_disabled if is_group_disabled else "disable" in test and test["disable"]
        )

        if "expression" in test and not is_disabled:
            if isinstance(test["expression"], list):
                for expression in test["expression"]:
                    yield YamlItem.from_parent(
                        self,
                        name=name,
                        test={**test, "expression": expression},
                        resource=subject,
                    )
            else:
                yield YamlItem.from_parent(
                    self,
                    name=name,
                    test=test,
                    resource=subject,
                )


class YamlItem(pytest.Item):
    def __init__(self, name, parent, test, resource=None):
        super().__init__(name, parent)

        self.test = test
        self.resource = resource

    def runtest(self):
        expression = self.test["expression"]
        resource = self.resource

        model = models[self.test["model"]] if "model" in self.test else None

        if "inputfile" in self.test:
            resource = resources[self.test["inputfile"]]

        variables = {"resource": resource}

        if "context" in self.test:
            variables["context"] = evaluate(resource, self.test["context"])[0]

        if "variables" in self.test:
            variables.update(self.test["variables"])

        error = self.test.get("error", False)
        if not isinstance(error, bool):
            raise ValueError(f"error must be true or false, got {error!r}")

        if error:
            # The engine raises plain Exception for most invalid expressions
            with pytest.raises(Exception):  # noqa: B017
                evaluate(resource, expression, variables, model)
        else:
            result = evaluate(resource, expression, variables, model)
            compare(result, self.test["result"])


def compare(l1, l2):
    # TODO REFACTOR
    if l1 == l2:
        assert True
    elif len(l1) == len(l2) == 1:
        e1 = l1[0]
        assert not isinstance(e1, FP_Type), f"evaluate() returned the internal {e1!r}"
        e2 = l2[0]
        if isinstance(e2, str):
            try:
                e2 = evaluate({}, e2)[0]
            except Exception:
                # Expected strings that are not FHIRPath, e.g. 'é', compare as written
                pass
        assert str(e1) == str(e2)
    else:
        raise AssertionError(f"{l1} != {l2}")
