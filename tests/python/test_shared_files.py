"""Files shared byte for byte by the workflows built from the template hold the bytes pinned here.

A shared file is edited in every repository that holds it, in one change, with its pin.
A repository that does not hold a file skips its pin. This file itself is shared; it is
compared by being identical everywhere, since it cannot hold its own hash.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

PINS: dict[str, str] = {
    ".editorconfig": "6c07396e9b60f03a8a6f3c10d665dac09074b3e1faccba233746a713f666c9e0",
    ".gitattributes": "a9028c52d21303c30d6eaa1028f8bc619d178bd3b2ec4e508eac8e4237c93e2a",
    ".github/zizmor.yml": "f085e486ee091cc1bc2d9c8dbeae9d42163bda9393fe984e6e170bb62a706e35",
    ".hadolint.yaml": "d3b12fb5a57cbd8be96ca80087a55b8a38219aed16d858f6e721d3b833087afd",
    ".markdownlint.yml": "693db12f0169a39fb9f9d19116779f9413bf2567d6ffb8e796e9c631d736567a",
    ".pre-commit-config.yaml": "940ff5bac1ae849eb42fe9af2d887d2e29ccd91ea083f36b22eaa96eb9b04741",
    ".prettierignore": "79b8e1dd160d8678c9a4d177762e90f105376269d874a6f9192f18f16ed88039",
    ".prettierrc.yml": "73e5233385270c99a7aeddb5dc9ac39db2db2d742798c3929067c6705f0e4403",
    ".yamllint.yml": "29d1dec87f039863161bfaf1030645958fde9278de9a6875165c3e98326316fe",
    "bin/check_containers.py": "6db240dae787611d3c82febc3b76cc11ca99644a1e67cb2b29e9f7647f7ddcaf",
    "bin/check_project.py": "a6b061bfdcc215b3caa630bb83828485e0c6aefb683c8f1e87b71a877bf64daa",
    "bin/check_run.sh": "52a6cdfd21d91d35469e3d27e12f4ceb49c23856bbc7d161be4e876e625b2b47",
    "bin/check_words.py": "e007f861de0f698541b49629549e4eeb1985f331e91b98a9c6c181ee66a7c48b",
    "bin/parameter_docs.py": "78b5d91be15fb470abaa76e72be511d53547c1a4ccce438ec0a2c8be6a6a5304",
    "bin/sync_helpers.py": "ec7a3c0f86c8334e5e328b7b21b40e48f91e5f6c49bdfe0edc6098f29243788a",
    "bin/task_tree.py": "8a8f63c1116423ba4d7a6398c5dc7722fb8b49ce647b7486b1d4391fb47028a1",
    "justfile": "1376666d93ba19bc706dce662b842b44a48438d6afbce37b7a31f17982529d5a",
    "renovate.json": "5811010f2dcba1b06bdf014e5c4ba356986dbfaaa80acb32dc0866332c5380c1",
    "ruff.toml": "b7156ea798d59a1a1a8209d4899abc581b90a720541aaa0eca38b96a7646c8af",
    "run.sh": "4339fa4677a1dc11a83d88431803b0b56ca7b38441d1dcc063907d573340a39d",
    "subworkflows/local/utils/help.nf": "ff6f2ee4494bfbb051bd253a6bf12eb9832e908a1b8281b547e308942c3a7e2c",
    "subworkflows/local/utils/stable.nf": "27b591d6b3450ddf6332763040916249b567a08ce40cb216629ba5cfc993e13d",
    "tests/python/conftest.py": "76cae6d3639d74ab8a653845d773c568b0c702be110a2f5975014fd7448c6fb4",
    "tests/python/test_helper_copies.py": "834a8e732c7b53b698489eb879a897b08e0754db974722be645201f36a367401",
    "tests/python/test_module_bundles.py": "26d3d30ef660ff687295d2192f9629b41de365ba81f35d3717f5e3df434cf8b5",
    "tests/python/test_module_contract.py": "f46f21b8aa16e8dd0074b218a2b420f017417aeeac27f052430b876b9015e23c",
    "tests/python/test_module_script_options.py": "6217b8afab51c0f30fe20ef75a5b05583d1d6ac30fdf8523213a6bc5af5509b2",
    "tests/python/test_parameter_docs.py": "02f4628c5542e78d05d7b8d73282abea9e922fa758b26032372d2fb2a7dbf9ba",
    "tests/python/test_published_logs.py": "9147b975675e4ee6ce683f7f62c9189a2399f987f05e8532ef3fb3fd0389e7f4",
    "tests/python/test_readme_task_tree.py": "9d44c9896dda0f8b12f77923e9a336109cb1b777c01ddb19955b2de25d226af4",
    "tests/python/test_requirements.py": "d1acb5cd5faac38d5e0b5e891e361f32a3b9ff8bf243f9f264a6e49e5059c25b",
    "tests/python/test_schema.py": "5ca97ac486e9cdff83c16103372e3a72d71ee9fbb0df245276dd8139d11cdaa0",
    "tests/python/test_selectors.py": "7d0797964f5b9a4d3cf89615a8b988527f56d056d7d57da5d6b671cacc430915",
    "tests/python/test_shared_blocks.py": "fe8a1ec9c86b0f232ba6bfdcc97d0eb0155afe33432795b5198de6baa0869267",
    "tests/python/test_task_tree.py": "b2b2b7df37d3a008dfd3b074883497a9f8e6677e2e01ab03278ab11be096b876",
    "tests/python/test_words.py": "1475b522bf18b3ea40f5e0cd7ac7bc344444d7759bf58eda1d2723365d7da953",
    "tests/python/test_workflow_rules.py": "6df83bf07f1b418d98b529ffbd6a0e9cc78d35c281ba7f7dd29366f72728d839",
    "tests/resume/check_resume.sh": "b497a5286606a8cf8d5e4d8e6d6181e27c06c9379e409b421bf2c98c9aea6373",
    "tests/resume/hash_diff.py": "e1425922edb3870f39f4bf21776f07d249bea68f8469825b7e713ae61e0a781d",
    "tests/shell/check_run.bats": "9537f82ef1355ac9bebee834a3cd1a46ebc1ccce27a7eae6d8c4f574a416503e",
    "tests/shell/run_sh.bats": "d58d4b4db598a4591472c2b397fd26413565e543c3328935106dc5e212cea29a",
}


@pytest.mark.parametrize("relative", sorted(PINS))
def test_the_shared_file_holds_its_pinned_bytes(relative: str) -> None:
    path = ROOT / relative
    if not path.is_file():
        pytest.skip(f"{relative} is not in this repository")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PINS[relative], (
        f"{relative} differs from the shared copy; edit every copy and its pin together"
    )
