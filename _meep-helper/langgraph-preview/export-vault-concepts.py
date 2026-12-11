"""Export the first lesson's approved concept vocabulary from the Vault."""

import argparse
import json
from pathlib import Path

import yaml


CONCEPTS = (
    "resolution",
    "convergence-check",
    "dft-accumulation",
    "mode-decomposition",
    "flux-spectrum",
)
RELATIONS = ("broader", "related", "requires", "contrasts_with")


def snapshot(schema_path):
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    concepts = {concept["id"]: concept for concept in schema["concepts"]}
    exported = {}
    for concept_id in CONCEPTS:
        concept = concepts[concept_id]
        exported[concept_id] = {
            "label": concept["label"],
            "aliases": concept.get("alt", {}),
            "edges": {
                relation: targets
                for relation in RELATIONS
                if (targets := [
                    target for target in concept.get(relation, []) if target in CONCEPTS
                ])
            },
        }
    return {"schemeVersion": schema["version"], "concepts": exported}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path, help="Vault concept-scheme.yaml")
    args = parser.parse_args()
    output = Path(__file__).with_name("vault-concepts.json")
    output.write_text(
        json.dumps(snapshot(args.schema), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
