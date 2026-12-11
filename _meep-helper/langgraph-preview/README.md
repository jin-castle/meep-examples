# Meep Helper local preview

From this directory with Node.js 22 or later:

```sh
npm ci
npm test
npm start
```

Open [the loopback preview](http://127.0.0.1:8795/) and click the bulb in the bottom-right corner. The widget supports English and Korean. **New chat** or a reload clears the conversation.

LangGraph carries the previous topic, relevant measurement and user-supplied grid inputs forward. It looks up the relevant Vault concepts and the existing Meep Helper index, rewords a weak query once, and asks for missing details if the second search still lacks evidence. Answers use the curated Meep 1.33.0 passages, with official citations and separate tutorial links.

The preview uses local retrieval and rule-based query rewriting. It does not call a model or live web search. The server binds to loopback and the widget keeps its state in tab memory.

## Local comparison

- 12 existing cases, including 11 complete answer and link comparisons plus the existing group of rejected inputs.
- 8 added scenarios cover bilingual follow-ups, distinguishing DFT field magnitude from power, resolving ambiguous power metrics, retry success, retry exhaustion, reset, and topic switching.

## Photonics Vault concept snapshot

The preview loads a local snapshot of concept labels, aliases and relationships from the Vault. The first lesson uses the connection from grid resolution to convergence and the connections between DFT accumulation, flux and mode decomposition. Transmission and reflection in the tutorial come from the selected guided mode. The answer passages and citation links are defined in the helper. The snapshot contains no Vault notes, definitions, run records, or filesystem paths.

To refresh the snapshot, use the Vault's Python environment with PyYAML and pass the path to its concept scheme.

~~~sh
python export-vault-concepts.py /path/to/Photonics-Agent-KB/wiki/05_schema/concept-scheme.yaml
~~~

When discussing a custom model, the helper uses Meep's wavelength guideline for lossless dielectrics and can estimate cells per wavelength and per supplied minimum feature. It keeps the tutorial's measured results in the tutorial context. The public helper can run independently of this preview directory.

## GitHub Pages build

With the locked dependencies installed, build the static helper into the repository's public folder.

~~~sh
npm exec --yes --package=esbuild@0.28.2 -- node build-pages.mjs ../../meep-helper
~~~

The published widget runs the same LangGraph workflow inside the visitor's tab. It loads the graph when the visitor asks a question. The standalone page opens the helper automatically. Add the embed=1 query parameter to show only the chat inside an iframe. Add lang=ko to start in Korean.
