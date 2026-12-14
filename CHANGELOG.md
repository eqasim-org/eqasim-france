# Changelog

## [1.7.0](https://github.com/eqasim-org/eqasim-france/compare/v1.6.0...v1.7.0) (2026-12-14)


### Features

* cleaning network after osm conversion ([#574](https://github.com/eqasim-org/eqasim-france/issues/574)) ([f485df5](https://github.com/eqasim-org/eqasim-france/commit/f485df5d5035e3dab5e9f0b58c512917e66a1fa0))


### Bug Fixes

* bump bhepop2 to solve a pandas 3.x.x compatibility issue ([#593](https://github.com/eqasim-org/eqasim-france/issues/593)) ([8120f90](https://github.com/eqasim-org/eqasim-france/commit/8120f90da6d2931ffa6a8da5e23ed9f3d7a1f9e2))
* **scripts:** handling when source is empty ([#573](https://github.com/eqasim-org/eqasim-france/issues/573)) ([82a8c87](https://github.com/eqasim-org/eqasim-france/commit/82a8c8774e6cb38e77b6dc226d64584a57167b4d))
* wrong urban type for households in municipalities without IRIS ([#594](https://github.com/eqasim-org/eqasim-france/issues/594)) ([05b68d4](https://github.com/eqasim-org/eqasim-france/commit/05b68d46076dd445da099352ca9df26536a1c3d6))

## [1.6.0](https://github.com/eqasim-org/eqasim-france/compare/v1.5.0...v1.6.0) (2026-10-14)


### Features

* add emc2 Gironde ([#325](https://github.com/eqasim-org/eqasim-france/issues/325)) ([1106ed5](https://github.com/eqasim-org/eqasim-france/commit/1106ed53f74cccd3b608553e164044a2601f53ed))
* add weekday support for EMP 2019 through MSS ([#571](https://github.com/eqasim-org/eqasim-france/issues/571)) ([a06a657](https://github.com/eqasim-org/eqasim-france/commit/a06a657be028f3e01c8850f6b536719f610ba86b))
* filter activity chains by weekday ([#474](https://github.com/eqasim-org/eqasim-france/issues/474)) ([c7d9fba](https://github.com/eqasim-org/eqasim-france/commit/c7d9fba163c57458031ffd70a90677fe9d35852f))
* Jenkinsfile - configurable agent label ([#567](https://github.com/eqasim-org/eqasim-france/issues/567)) ([30ffbd6](https://github.com/eqasim-org/eqasim-france/commit/30ffbd60efcc1603164fd2559e5e996363eac082))
* Jenkinsfile ([#556](https://github.com/eqasim-org/eqasim-france/issues/556)) ([a9db00c](https://github.com/eqasim-org/eqasim-france/commit/a9db00cf776244874fd2c80c7ce2281b69180c69))
* output home and work locations separately ([#559](https://github.com/eqasim-org/eqasim-france/issues/559)) ([235b69b](https://github.com/eqasim-org/eqasim-france/commit/235b69bf62be98dcaec9849073478ad8d992c290))
* utility scripts for automatic data download ([#500](https://github.com/eqasim-org/eqasim-france/issues/500)) ([5a3265e](https://github.com/eqasim-org/eqasim-france/commit/5a3265e005eb208888ce5e162332a9c17af214fa))


### Bug Fixes

* adding "processed" stage for hts / commute distance for the weekend ([#561](https://github.com/eqasim-org/eqasim-france/issues/561)) ([091e865](https://github.com/eqasim-org/eqasim-france/commit/091e8652c6a077019ac42524ecc00259c83e909b))
* considering java versions of the form "X.Y.Z...." ([#568](https://github.com/eqasim-org/eqasim-france/issues/568)) ([7557d28](https://github.com/eqasim-org/eqasim-france/commit/7557d283689d14d6cec83df46f614007e6bcd765))
* meaningful error message after weekday filters ([#563](https://github.com/eqasim-org/eqasim-france/issues/563)) ([f388481](https://github.com/eqasim-org/eqasim-france/commit/f38848179551be00456ce6e49428c12fd823b9e5))
* modernize version checking for Java etc ([#557](https://github.com/eqasim-org/eqasim-france/issues/557)) ([28512ab](https://github.com/eqasim-org/eqasim-france/commit/28512abc6ae035278b8a2bac05235d5178a1bbe3))
* municipalities in bpe ([#558](https://github.com/eqasim-org/eqasim-france/issues/558)) ([b2661e3](https://github.com/eqasim-org/eqasim-france/commit/b2661e3283592e9d8c5e120530dd8ec956c96589))
* od data without missing observations ([#552](https://github.com/eqasim-org/eqasim-france/issues/552)) ([cf26b29](https://github.com/eqasim-org/eqasim-france/commit/cf26b2936414cb25add972a8abb9c6eb04673fd8))
* order of generated municipalities ([#553](https://github.com/eqasim-org/eqasim-france/issues/553)) ([db383cd](https://github.com/eqasim-org/eqasim-france/commit/db383cd8ac1246db606732d84b9f7c622ec7467c))
* proper treatment of Sunday in EGT 2010 ([#562](https://github.com/eqasim-org/eqasim-france/issues/562)) ([de88908](https://github.com/eqasim-org/eqasim-france/commit/de88908cb44487decaee94ed9c9194ab4b293b6d))
* surveys without weekdays and mobisurv weekday handling ([#566](https://github.com/eqasim-org/eqasim-france/issues/566)) ([357c8eb](https://github.com/eqasim-org/eqasim-france/commit/357c8eb5859b0ed36f208bb1a8bc804fb6357651))
* update egt 2010 data when weekend available ([#560](https://github.com/eqasim-org/eqasim-france/issues/560)) ([ee1210b](https://github.com/eqasim-org/eqasim-france/commit/ee1210b17f4acac219678ba05fc4b0532c7915dd))

## [1.5.0](https://github.com/eqasim-org/eqasim-france/compare/v1.4.0...v1.5.0) (2026-09-10)


### Features

* add escort purpose ([#495](https://github.com/eqasim-org/eqasim-france/issues/495)) ([896e2d1](https://github.com/eqasim-org/eqasim-france/commit/896e2d1cf63071d7aa9171fa076758379459365e))
* add motorcycles ([#384](https://github.com/eqasim-org/eqasim-france/issues/384)) ([5f1796b](https://github.com/eqasim-org/eqasim-france/commit/5f1796ba0b10d9fa973c7b8338ab54caecdb9004))
* add number of cars and motorcycles to output ([#494](https://github.com/eqasim-org/eqasim-france/issues/494)) ([3e075f3](https://github.com/eqasim-org/eqasim-france/commit/3e075f32382e144f41e0e7eb86f52f91007bec93))
* add output generation for primary and secondary locations ([#390](https://github.com/eqasim-org/eqasim-france/issues/390)) ([d78e8f9](https://github.com/eqasim-org/eqasim-france/commit/d78e8f9b9b1302124dd17ad8c76b50c71ff4e775))
* add professional_activity variable ([#487](https://github.com/eqasim-org/eqasim-france/issues/487)) ([786d28e](https://github.com/eqasim-org/eqasim-france/commit/786d28ed55b8d23c68b79a417da97a2bf234e05a))
* add support for HTS import with MobiSurvStd ([#346](https://github.com/eqasim-org/eqasim-france/issues/346)) ([5cd2196](https://github.com/eqasim-org/eqasim-france/commit/5cd2196051375b463417b51b1cc2e117c06b8d33))
* configurable CRS and better consideration of DOM/TOM territories ([#511](https://github.com/eqasim-org/eqasim-france/issues/511)) ([860772d](https://github.com/eqasim-org/eqasim-france/commit/860772d097f4e89bcccd40ac16428fe4b8d7b471))
* custom census attributes ([#516](https://github.com/eqasim-org/eqasim-france/issues/516)) ([2191d79](https://github.com/eqasim-org/eqasim-france/commit/2191d798f73da419e7de8128b0e5e9fbdcf424c6))
* extend primary location for employed persons ([#536](https://github.com/eqasim-org/eqasim-france/issues/536)) ([b3e02af](https://github.com/eqasim-org/eqasim-france/commit/b3e02af2e1f134da5d0b93e9438a85a5beae9310))
* force field in secondary location assignment ([#385](https://github.com/eqasim-org/eqasim-france/issues/385)) ([8cf5c6b](https://github.com/eqasim-org/eqasim-france/commit/8cf5c6b04063f9d3b347f84e261d1eceb86f6edb))
* load bdtopo and ban files on the requested departements only ([#535](https://github.com/eqasim-org/eqasim-france/issues/535)) ([06fd38b](https://github.com/eqasim-org/eqasim-france/commit/06fd38bb5b5ec8801ec3bfa82d781ad5e3772b4c))
* matching of home locations by housing type ([#547](https://github.com/eqasim-org/eqasim-france/issues/547)) ([3c5968a](https://github.com/eqasim-org/eqasim-france/commit/3c5968a2788c7d295474a2ce17ab87daf4f00724))
* switching to uv for dependency management ([#498](https://github.com/eqasim-org/eqasim-france/issues/498)) ([da91635](https://github.com/eqasim-org/eqasim-france/commit/da9163545e33f1d4da37a2cdc39cb32e8492cdcd))
* use sparse work/education od matrix ([#546](https://github.com/eqasim-org/eqasim-france/issues/546)) ([01bf66b](https://github.com/eqasim-org/eqasim-france/commit/01bf66b23eb7ae44129808f9e807e3a24100780b))
* write detailed location information ([#437](https://github.com/eqasim-org/eqasim-france/issues/437)) ([8f1be24](https://github.com/eqasim-org/eqasim-france/commit/8f1be249c8e007f177c670a9d3e089c4f75a477e))
* write legs when mode choice is active ([#480](https://github.com/eqasim-org/eqasim-france/issues/480)) ([81ec3fd](https://github.com/eqasim-org/eqasim-france/commit/81ec3fd66e0c8c59711169bf6459e355129d0e7d))


### Bug Fixes

* bdtopo in Ardennes ([#542](https://github.com/eqasim-org/eqasim-france/issues/542)) ([9e17f07](https://github.com/eqasim-org/eqasim-france/commit/9e17f07590d902a8306b92926af4df117e842d59))
* bike availability drop ([#509](https://github.com/eqasim-org/eqasim-france/issues/509)) ([ada136b](https://github.com/eqasim-org/eqasim-france/commit/ada136b6d3bec1ec97a000737c026200170a367e))
* building pt2matsim didn't skip tests anymore ([#506](https://github.com/eqasim-org/eqasim-france/issues/506)) ([b27c1a9](https://github.com/eqasim-org/eqasim-france/commit/b27c1a9faf33ca3ee5ca86048a4b936ebd1090b4))
* documentation and verification for sirene and iris ([#527](https://github.com/eqasim-org/eqasim-france/issues/527)) ([d66cada](https://github.com/eqasim-org/eqasim-france/commit/d66cadac56dce0cdc1b5c819ddb534537aa70681))
* fix od fix_origins ([#503](https://github.com/eqasim-org/eqasim-france/issues/503)) ([db788e5](https://github.com/eqasim-org/eqasim-france/commit/db788e52fc3669bf7a44dddb68b0f154c7a20e7a))
* GTFS-related problems ([#521](https://github.com/eqasim-org/eqasim-france/issues/521)) ([66969c7](https://github.com/eqasim-org/eqasim-france/commit/66969c754519ddb205ae1c182581060abb8ae491))
* **matsim:** properly configuring activity params ([#531](https://github.com/eqasim-org/eqasim-france/issues/531)) ([eeeb322](https://github.com/eqasim-org/eqasim-france/commit/eeeb322b935ee2795c97777cc2a8c6f881f889b1))
* missing hts identifiers in matsim population ([#522](https://github.com/eqasim-org/eqasim-france/issues/522)) ([38573e1](https://github.com/eqasim-org/eqasim-france/commit/38573e1d23e1c4c2d7a049b82228c45e25a946fa))
* missing municipalities in sirene ([#541](https://github.com/eqasim-org/eqasim-france/issues/541)) ([718b2ed](https://github.com/eqasim-org/eqasim-france/commit/718b2ed127a2e39af03f4e3fe1316c71cca399e8))
* municipality code of Aurselles ([#537](https://github.com/eqasim-org/eqasim-france/issues/537)) ([e5c365c](https://github.com/eqasim-org/eqasim-france/commit/e5c365c4937be2e47d78933f571b0d877fcd074d))
* numerical errors in gtfs treatment and multinomial sampling for primary locations ([#447](https://github.com/eqasim-org/eqasim-france/issues/447)) ([61cbb7f](https://github.com/eqasim-org/eqasim-france/commit/61cbb7fbec9b8f38880adb9cca9cc7321512cf5f))
* optional agency id in GTFS ([#512](https://github.com/eqasim-org/eqasim-france/issues/512)) ([3f669d6](https://github.com/eqasim-org/eqasim-france/commit/3f669d616d993651f5b8148a4a1ebc12aae043fe))
* population sampling and validation ([#515](https://github.com/eqasim-org/eqasim-france/issues/515)) ([004c62d](https://github.com/eqasim-org/eqasim-france/commit/004c62db78e29202b479af1086560ffed6f04ba1))
* properly treat PCS2020 in census data ([#466](https://github.com/eqasim-org/eqasim-france/issues/466)) ([16a9f84](https://github.com/eqasim-org/eqasim-france/commit/16a9f843af23320df8fc1694b1f9868b637fd762))
* read actual urban type with MobiSurvStd ([#485](https://github.com/eqasim-org/eqasim-france/issues/485)) ([dfce495](https://github.com/eqasim-org/eqasim-france/commit/dfce4957b27b93237d792e6405b67629558566e3))
* relax excess municipalities check ([#551](https://github.com/eqasim-org/eqasim-france/issues/551)) ([bedeab1](https://github.com/eqasim-org/eqasim-france/commit/bedeab1e867aee64f488f5b52e1624dee605ef13))
* selection of departments in sirene ([#549](https://github.com/eqasim-org/eqasim-france/issues/549)) ([6f67a91](https://github.com/eqasim-org/eqasim-france/commit/6f67a91a19c2d0030c5ce1a9e03a575ff9c163bc))
* support for children below 5 ([#492](https://github.com/eqasim-org/eqasim-france/issues/492)) ([2fade7c](https://github.com/eqasim-org/eqasim-france/commit/2fade7c18303dc56705b55dd22d5723f094c4047))
* update bpe to 2025 ([#540](https://github.com/eqasim-org/eqasim-france/issues/540)) ([d4b9675](https://github.com/eqasim-org/eqasim-france/commit/d4b9675a89b129a76b6f6c37bffb767672cc9bf0))


### Performance Improvements

* reduce memory footprint of od cleaning ([#538](https://github.com/eqasim-org/eqasim-france/issues/538)) ([524bb74](https://github.com/eqasim-org/eqasim-france/commit/524bb7493fd4d0529f091d39e05bb550a2faabf3))

## [1.4.0](https://github.com/eqasim-org/eqasim-france/compare/v1.3.0...v1.4.0) (2026-02-19)


### Features

* add carAvail attribute for standard MATSim ([#315](https://github.com/eqasim-org/eqasim-france/issues/315)) ([a639bb4](https://github.com/eqasim-org/eqasim-france/commit/a639bb456d8c75fcbc0332def917ae539816845b))
* Add docker and apptainer containers ([#274](https://github.com/eqasim-org/eqasim-france/issues/274)) ([e70a297](https://github.com/eqasim-org/eqasim-france/commit/e70a29701ea6da004526dc18cea13c3c5ca8f401))
* **data:** support emp 2019  ([#298](https://github.com/eqasim-org/eqasim-france/issues/298)) ([e280e27](https://github.com/eqasim-org/eqasim-france/commit/e280e27ea7dcfffee7ab160567886838300176c0))
* **data:** use parquet format for SIRENE data ([#348](https://github.com/eqasim-org/eqasim-france/issues/348)) ([8962295](https://github.com/eqasim-org/eqasim-france/commit/896229550572a873aacea993de854d0b25c20def))
* Full MATSim run, Scenario Cutter and Acoustic maps ([#337](https://github.com/eqasim-org/eqasim-france/issues/337)) ([5435ab6](https://github.com/eqasim-org/eqasim-france/commit/5435ab64a6f25da2a2ec908a6123d0414572bae6))
* handle GTFS without location types ([#309](https://github.com/eqasim-org/eqasim-france/issues/309)) ([4a372d0](https://github.com/eqasim-org/eqasim-france/commit/4a372d09ec56e0c12e1d0cd45cc4ce3420bcd275))
* improve testing ([#422](https://github.com/eqasim-org/eqasim-france/issues/422)) ([c98bfd2](https://github.com/eqasim-org/eqasim-france/commit/c98bfd2d78f66913d3beb9007fd942df48a124f9))
* make use of osmium instead of osmosis ([#321](https://github.com/eqasim-org/eqasim-france/issues/321)) ([2c985ae](https://github.com/eqasim-org/eqasim-france/commit/2c985ae7f86e2fc372ecc49bfc14db4c78df6006))
* optionally use local maven cache ([#316](https://github.com/eqasim-org/eqasim-france/issues/316)) ([f84b295](https://github.com/eqasim-org/eqasim-france/commit/f84b295c5d0ef4e9377d878dbcbedee841f7ae86))
* update projections functionality by department ([#270](https://github.com/eqasim-org/eqasim-france/issues/270)) ([6e17a25](https://github.com/eqasim-org/eqasim-france/commit/6e17a25f4c49fd41c12e5a584c6746dddf313936))
* update to modern numpy rng ([#423](https://github.com/eqasim-org/eqasim-france/issues/423)) ([7401c60](https://github.com/eqasim-org/eqasim-france/commit/7401c600d12d4228d4cd56b24bda336569b4dc81))


### Bug Fixes

* **analysis:** correct and improve population analysis ([#299](https://github.com/eqasim-org/eqasim-france/issues/299)) ([de8d1a2](https://github.com/eqasim-org/eqasim-france/commit/de8d1a2007f43dc7d559e3c98cd688bac05660a0))
* avoid devalidation of gtfs stage ([#387](https://github.com/eqasim-org/eqasim-france/issues/387)) ([299e757](https://github.com/eqasim-org/eqasim-france/commit/299e7571b8cf3ccba4e3fc6f42a3dd2f27a7f019))
* **data:** update BPE to 2024 version ([#347](https://github.com/eqasim-org/eqasim-france/issues/347)) ([20664aa](https://github.com/eqasim-org/eqasim-france/commit/20664aab65d9b6150566dd8eff436db93ba449f3))
* handling of attribute collisions in gtfs ([#428](https://github.com/eqasim-org/eqasim-france/issues/428)) ([a2afaa6](https://github.com/eqasim-org/eqasim-france/commit/a2afaa6f0cc42935a6e6b710189af0bc24e73236))
* improve schools numbers ([#300](https://github.com/eqasim-org/eqasim-france/issues/300)) ([dd7d779](https://github.com/eqasim-org/eqasim-france/commit/dd7d7790e0ab7ecede5cb6a7efef5f9bd59d81ad))
* make processes option volatile ([#438](https://github.com/eqasim-org/eqasim-france/issues/438)) ([2e17910](https://github.com/eqasim-org/eqasim-france/commit/2e17910ba9196b6bd9cdf3575a61c14e3e417848))
* potential improvement of determinism in statistical matching ([#414](https://github.com/eqasim-org/eqasim-france/issues/414)) ([97f0be2](https://github.com/eqasim-org/eqasim-france/commit/97f0be288871fe1d86b7c97acf7783029e180dac))
* restructuring of the runtime stages ([#439](https://github.com/eqasim-org/eqasim-france/issues/439)) ([3a22613](https://github.com/eqasim-org/eqasim-france/commit/3a2261345f9156f12652be7f7a4c9e57f60a3c36))
* url for mobpro in data test script ([#443](https://github.com/eqasim-org/eqasim-france/issues/443)) ([76c1c3a](https://github.com/eqasim-org/eqasim-france/commit/76c1c3af1138921ef921b8f0f97c5c2bf21a35c5))
* **vehicles:** use valid hbefa keys for vehicle types ([#343](https://github.com/eqasim-org/eqasim-france/issues/343)) ([791369c](https://github.com/eqasim-org/eqasim-france/commit/791369c6fe1d49ff2edbd3ac5312490e89ca8f63))
* write crs for matsim ([#407](https://github.com/eqasim-org/eqasim-france/issues/407)) ([2460005](https://github.com/eqasim-org/eqasim-france/commit/24600054c57d1b8acf8559b686d93da6df8b0308))

## [1.3.0](https://github.com/eqasim-org/eqasim-france/compare/v1.2.0...v1.3.0) (2025-01-06)


### Features

* add a full config with all possible entries ([#273](https://github.com/eqasim-org/eqasim-france/issues/273)) ([3034923](https://github.com/eqasim-org/eqasim-france/commit/3034923d88c751133039e55ee0a593915044407a))
* add mode choice stage ([#195](https://github.com/eqasim-org/eqasim-france/issues/195)) ([24650e9](https://github.com/eqasim-org/eqasim-france/commit/24650e9a3f20779cdadcb1d55e13aabc6c96cf5d))
* Add more configurable paths for input data. ([#144](https://github.com/eqasim-org/eqasim-france/issues/144)) ([15d8c2b](https://github.com/eqasim-org/eqasim-france/commit/15d8c2b533b2cf5f6f2258929e8eb0102ce656d0))
* add municipality info ([#258](https://github.com/eqasim-org/eqasim-france/issues/258)) ([e82ae98](https://github.com/eqasim-org/eqasim-france/commit/e82ae98861b85ff93086cc1f4f7c143cf2101589))
* Add option to export detailed link geometries ([#125](https://github.com/eqasim-org/eqasim-france/issues/125)) ([d9a1519](https://github.com/eqasim-org/eqasim-france/commit/d9a151932c0cbb5f93de3e37067112a36df62065))
* Add vehicles to households output ([#149](https://github.com/eqasim-org/eqasim-france/issues/149)) ([9e143c2](https://github.com/eqasim-org/eqasim-france/commit/9e143c25f74bf80350f67a1f314a0525a8380e6b))
* Detect GTFS files in gtfs directory ([#176](https://github.com/eqasim-org/eqasim-france/issues/176)) ([716fe65](https://github.com/eqasim-org/eqasim-france/commit/716fe65bc3436f7def5035fcd55d5c6a6bbc3066))
* Generating PT legs during mode choice + skipping routing during mode choice + update to Eqasim 1.5.0 (v2) ([#230](https://github.com/eqasim-org/eqasim-france/issues/230)) ([00259df](https://github.com/eqasim-org/eqasim-france/commit/00259df99917adffd2a83b6b09de42198c79a1a4))
* improve handling of projections ([#236](https://github.com/eqasim-org/eqasim-france/issues/236)) ([a70b2a3](https://github.com/eqasim-org/eqasim-france/commit/a70b2a34fef877a115410f28d4cd28ce0104a19a))
* improved location of activities and outputs analysis ([#252](https://github.com/eqasim-org/eqasim-france/issues/252)) ([c2224ec](https://github.com/eqasim-org/eqasim-france/commit/c2224ec5c4a197dff39fcce2a035e1fe204a7c4b))
* integrate vehicles by default ([#233](https://github.com/eqasim-org/eqasim-france/issues/233)) ([66969ab](https://github.com/eqasim-org/eqasim-france/commit/66969ab776998927329b507d6c094c44d6cbf438))
* Introduce buildings with attached addresses and weights based on available housing ([#184](https://github.com/eqasim-org/eqasim-france/issues/184)) ([3cbf36a](https://github.com/eqasim-org/eqasim-france/commit/3cbf36a7ba44d940f2075fb6b5b26c65d4639d72))
* Load all input data from zip archives instead of unpacking the files before ([#166](https://github.com/eqasim-org/eqasim-france/issues/166)) ([4abd860](https://github.com/eqasim-org/eqasim-france/commit/4abd8607b96608fc60aad662a7029dabe5fe9c2d))
* load BD-TOPO by department ([#179](https://github.com/eqasim-org/eqasim-france/issues/179)) ([721fe9e](https://github.com/eqasim-org/eqasim-france/commit/721fe9ed22d85a004c7a0996f4d3083a449d0a29))
* optionally not run MATSim ([#231](https://github.com/eqasim-org/eqasim-france/issues/231)) ([b953b42](https://github.com/eqasim-org/eqasim-france/commit/b953b42addfbdb78dce0d9fce4ad6d9ec91c0923))
* **output:** export all outputs in parquet files ([#238](https://github.com/eqasim-org/eqasim-france/issues/238)) ([d90d93e](https://github.com/eqasim-org/eqasim-france/commit/d90d93ec91be8a5d98fbcbb37e141db1d6b25bad))
* Simplify management of BD-TOPO data ([#186](https://github.com/eqasim-org/eqasim-france/issues/186)) ([62b3245](https://github.com/eqasim-org/eqasim-france/commit/62b3245d9b41fb82e05eae4a8a605f3ec292a5e1))
* update latest input data ([#289](https://github.com/eqasim-org/eqasim-france/issues/289)) ([d9b1b78](https://github.com/eqasim-org/eqasim-france/commit/d9b1b78b78452deaab6969156f447b71e50f3d57))
* use bhepop2 package for income assignment ([#243](https://github.com/eqasim-org/eqasim-france/issues/243)) ([f74bd98](https://github.com/eqasim-org/eqasim-france/commit/f74bd98d838be5114d5cac7aa23e73a031a868ee))
* use future population projections ([#210](https://github.com/eqasim-org/eqasim-france/issues/210)) ([f5f3666](https://github.com/eqasim-org/eqasim-france/commit/f5f36666a2d1350093657f7d46bf41dc0e33dfb5))
* use urban typology for activity chain matching ([#209](https://github.com/eqasim-org/eqasim-france/issues/209)) ([43af03e](https://github.com/eqasim-org/eqasim-france/commit/43af03e312ef46c887fddc428b62b0063bb9bfd0))
* verify availability of open data ([#226](https://github.com/eqasim-org/eqasim-france/issues/226)) ([b0c45cc](https://github.com/eqasim-org/eqasim-france/commit/b0c45cc956a80b5679e2f4e16ffa6177d96b86ac))


### Bug Fixes

* Arbitrary order of week days in merged GTFS ([#131](https://github.com/eqasim-org/eqasim-france/issues/131)) ([f963e3b](https://github.com/eqasim-org/eqasim-france/commit/f963e3b2eeb06fbabf15ff872610c9df0d3b5535))
* avoid regenerating OSM when population changes ([#265](https://github.com/eqasim-org/eqasim-france/issues/265)) ([f08437f](https://github.com/eqasim-org/eqasim-france/commit/f08437f5ff2a815ce3890b29faf17c816fa105fc))
* Behaviour of shutil.which ([#128](https://github.com/eqasim-org/eqasim-france/issues/128)) ([2879603](https://github.com/eqasim-org/eqasim-france/commit/2879603d10dc8e5b178b86e89fe7ce42dfd37d01))
* compatibility with older git ([#227](https://github.com/eqasim-org/eqasim-france/issues/227)) ([3a4b23b](https://github.com/eqasim-org/eqasim-france/commit/3a4b23b2e27c8b8c565f8014fc2de64854ab1531))
* conda dependencies ([#214](https://github.com/eqasim-org/eqasim-france/issues/214)) ([ea93307](https://github.com/eqasim-org/eqasim-france/commit/ea93307cdbe14752e9e49df4eae2505eb0d024b6))
* error when using urban_type and egt 2010 ([#267](https://github.com/eqasim-org/eqasim-france/issues/267)) ([7f73d12](https://github.com/eqasim-org/eqasim-france/commit/7f73d120f862276153c152cddf6bcf162399ceb4))
* Fix coordinates format (commas vs points) in BPE. ([#142](https://github.com/eqasim-org/eqasim-france/issues/142)) ([8ccc958](https://github.com/eqasim-org/eqasim-france/commit/8ccc95880591dd240b82ce64308e491b8dbb0946))
* Fix raw mode recognition in ENTD. ([#143](https://github.com/eqasim-org/eqasim-france/issues/143)) ([a597d65](https://github.com/eqasim-org/eqasim-france/commit/a597d6505504d5315a9ef7c652ef1d70ac360c7e))
* Properly treat non-movers in EDGT 44 ([#133](https://github.com/eqasim-org/eqasim-france/issues/133)) ([09ed87a](https://github.com/eqasim-org/eqasim-france/commit/09ed87ae47703d519fc90ef7080f775358412a73))
* Properly treat non-movers in EDGT Lyon ADISP data ([#169](https://github.com/eqasim-org/eqasim-france/issues/169)) ([282b857](https://github.com/eqasim-org/eqasim-france/commit/282b8579a0b1500fd281cc049aff0f7ed1895b88))
* random seeds in secondary location model ([#246](https://github.com/eqasim-org/eqasim-france/issues/246)) ([be43c17](https://github.com/eqasim-org/eqasim-france/commit/be43c17f87ed3339f2ca872e08e0a5c991fe14ee))
* read order for files discovered using glob ([#203](https://github.com/eqasim-org/eqasim-france/issues/203)) ([a2ba98d](https://github.com/eqasim-org/eqasim-france/commit/a2ba98de31026d3a9696a516949a774bdea4e8d9))
* Remaining bug when loading BPE 2019 ([#132](https://github.com/eqasim-org/eqasim-france/issues/132)) ([3457a46](https://github.com/eqasim-org/eqasim-france/commit/3457a468443e0cfb0d848ad6bb07f366570081ed))
* repairing of completely overlapping trips in ENTD ([#247](https://github.com/eqasim-org/eqasim-france/issues/247)) ([5e98fbe](https://github.com/eqasim-org/eqasim-france/commit/5e98fbe224b77e559226ffe9a48f8e3565cc95b4))
* Resolve segfault in statistical matching ([#183](https://github.com/eqasim-org/eqasim-france/issues/183)) ([3198174](https://github.com/eqasim-org/eqasim-france/commit/319817450cf50b5181dc49025a8f001fd2db6689))
* shuffling of primary location candidates ([#242](https://github.com/eqasim-org/eqasim-france/issues/242)) ([e892be8](https://github.com/eqasim-org/eqasim-france/commit/e892be8e4d4d81857d1b68c0427d05cecff78ac9))
* Update documentation to updated data sets ([#160](https://github.com/eqasim-org/eqasim-france/issues/160)) ([1281d93](https://github.com/eqasim-org/eqasim-france/commit/1281d937a0c696ceeec9d35d03989c1d220e3438))
* Update git commit in meta.json ([#181](https://github.com/eqasim-org/eqasim-france/issues/181)) ([305569c](https://github.com/eqasim-org/eqasim-france/commit/305569c071c87734b87220991cc096668c9d850d))
* Update Levenshtein dependency ([#134](https://github.com/eqasim-org/eqasim-france/issues/134)) ([1aecebb](https://github.com/eqasim-org/eqasim-france/commit/1aecebb25f1d0dcfd4e332f7f5c8578eb146ff97))
* Update of outdated data sets to 2019 ([#153](https://github.com/eqasim-org/eqasim-france/issues/153)) ([2daab1d](https://github.com/eqasim-org/eqasim-france/commit/2daab1dfb6d2d5e6c49661f12435857bfbba0cd1))
* update pyarrow to latest version ([#241](https://github.com/eqasim-org/eqasim-france/issues/241)) ([39281ae](https://github.com/eqasim-org/eqasim-france/commit/39281ae63ca3dd42abaada3512dc8d5a91397f0c))
* Update to BPE 2021 ([#130](https://github.com/eqasim-org/eqasim-france/issues/130)) ([1d797a6](https://github.com/eqasim-org/eqasim-france/commit/1d797a67ae1743d1b82c6f2620c3da5a4f08a145))
* version of openpyxl ([#173](https://github.com/eqasim-org/eqasim-france/issues/173)) ([776fcfa](https://github.com/eqasim-org/eqasim-france/commit/776fcfae4ad5b78204fb8dcedbdb22466008f593))
