(reference-configuration)=
# Configuration file

The pipeline is run with [synpp](https://github.com/eqasim-org/synpp), which reads a YAML
configuration file:

```bash
python -m synpp config.yml
```

## Structure

The configuration file can contain the following top-level keys. They are read by synpp,
not by the stages of eqasim.

| Key | Description |
|---|---|
| `working_directory` | Directory where the result of every stage is cached; see {ref}`below <reference-run>` for when a stage is run again. |
| `run` | List of the stages to run, see {ref}`below <reference-run>`. synpp also runs the stages they depend on, if their result in the cache is not already up to date. |
| `config` | The configuration options used by the stages, see {ref}`reference-options`. |
| `dryrun` | Optional, `false` by default. If `true`, synpp resolves the stages and their options, by calling their `configure` functions, and runs nothing. |
| `externals` | Optional. Maps stage names to Python files: synpp loads these stages from the given files instead of the repository, which allows replacing or adding stages without modifying the code. |
| `aliases` | Optional. Maps stage names to other stage names: wherever the first name is used, in `run` or as a dependency, synpp uses the second one instead. |

Among the options of the `config` section, synpp itself also reads `processes`, the
number of processes that stages can use for parallel computations.

(reference-run)=
## The `run` section

Each item of the `run` section is the name of a stage. synpp runs these stages and, before
them, the stages they depend on whose result in the cache is missing or out of date. The
stages of the `run` section are run every time, even when their result is in the cache.
The other stages are run again when:

- the code of their module changes (a change in a module that they import does not count);
- one of their options changes, except the volatile ones;
- what their `validate` function checks changes: for most of the stages that read files
  from `data_path`, the size of these files;
- one of the stages they depend on is run again;
- their result is missing from the cache.

```yaml
run:
  - synthesis.output
  - matsim.output
```

An item can also be written `- stage.name: {option: value}` to run the stage with
specific option values, which also apply to the stages it depends on.

Any stage can be listed, but only the stages below write files outside the cache, mostly to
{ref}`output_path <option-output-path>`. Some of them are also run before others, as
`matsim.output` before `matsim.simulation.full_run`. They are all listed in the `run` section of
[`config_full.yml`](https://github.com/eqasim-org/eqasim-france/blob/main/config_full.yml).
The other stages compute intermediate results, which are only kept in the cache. The files
written to `output_path` and their columns are described in {ref}`reference-outputs`.
