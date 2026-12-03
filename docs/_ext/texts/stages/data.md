The `data/` folder reads the input data from `data_path` (except, by default, the emission
factors of `data.hbefa.raw`) and prepares them for the
other stages. Each subfolder handles one data source or a few related ones; in several of
them, a `raw` stage loads the files and a `cleaned` stage standardizes them:

- the population census and its commuting flows (`data.census`, `data.od`);
- the household travel surveys (`data.hts`), among which `data.hts.selected` picks the one
  given by the `hts` option;
- the zoning of the study area and the area of the scenario cutter (`data.spatial`,
  `data.cutter`);
- the Filosofi income data (`data.income`);
- the buildings, addresses, Filosofi 200 m tiles, enterprises and facilities used as
  activity locations (`data.bdtopo`, `data.ban`, `data.tiles`, `data.sirene`, `data.bpe`,
  `data.external`);
- the road network and the public transport schedules (`data.osm`, `data.gtfs`);
- the vehicle fleet and the emission factors (`data.vehicles`, `data.hbefa`).

Most results are only kept in the cache, but `data.hts.output`, `data.gtfs.output` and
`data.sirene.output` export prepared data to `output_path`, for use outside the pipeline.
The files to download are listed in {doc}`/population/population_data` and
{doc}`/simulation/simulation_data`.
