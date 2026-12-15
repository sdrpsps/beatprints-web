# Changelog

## [1.6.1](https://github.com/sdrpsps/beatprints-web/compare/v1.6.0...v1.6.1) (2026-12-15)


### Performance Improvements

* **api:** stream poster batches in completion order ([d70130c](https://github.com/sdrpsps/beatprints-web/commit/d70130c0cd6b962e8fd3246060134fe04558c01c))
* **api:** stream poster batches in completion order ([54a0676](https://github.com/sdrpsps/beatprints-web/commit/54a06761f9a907227bf7c7a0e5fc23e7e8a55fc2))

## [1.6.0](https://github.com/sdrpsps/beatprints-web/compare/v1.5.0...v1.6.0) (2026-12-15)


### Features

* **api:** generate multi-theme poster batches with automatic concurrency limits ([1e1f7fa](https://github.com/sdrpsps/beatprints-web/commit/1e1f7fa3a065a42f24091cc8a61b8cbb92aac016))

## [1.5.0](https://github.com/sdrpsps/beatprints-web/compare/v1.4.1...v1.5.0) (2026-11-17)


### Features

* add regional music selection and localized experience ([#27](https://github.com/sdrpsps/beatprints-web/issues/27)) ([dfe6082](https://github.com/sdrpsps/beatprints-web/commit/dfe60823e9c455ab2de9e7d1105bce2aca52a63c))


### Bug Fixes

* **ci:** publish manifest after skipped PR check ([51e27e8](https://github.com/sdrpsps/beatprints-web/commit/51e27e87f0462bc2dd25d0fadf66d6c326363e0a))
* publish release image manifest after PR check ([386f8dc](https://github.com/sdrpsps/beatprints-web/commit/386f8dc1504ac5dfe8843ddae59f571d078fdebc))

### PR #27 commit details

* feat: add Apple Music catalog search ([37ba228](https://github.com/sdrpsps/beatprints-web/commit/37ba22856de70b6c0feb18d52ca40c8bce1036ee))
* feat(api): expose enabled integrations through capabilities API ([a74b52e](https://github.com/sdrpsps/beatprints-web/commit/a74b52ed30e18a282505e29993b656bcdf8ec2c2))
* feat(web): drive integration choices from backend capabilities ([7043793](https://github.com/sdrpsps/beatprints-web/commit/7043793d74df400b5fc0988d97584e328094f466))
* feat: add music region selection and Apple Music search fallback ([4f9e4fe](https://github.com/sdrpsps/beatprints-web/commit/4f9e4fe8cc017cecb93f3583f126f03df671fe31))
* perf(web): virtualize region picker options ([8a2ab9f](https://github.com/sdrpsps/beatprints-web/commit/8a2ab9f7d9982d9e4393c4cfdd6d6583f053ddc2))
* feat: add localized homepages and release notes ([70bc9a9](https://github.com/sdrpsps/beatprints-web/commit/70bc9a9b9f4ee7f92579d96ae0ed99cebc98fc23))
* fix: harden release workflow and regional matching ([9474ae6](https://github.com/sdrpsps/beatprints-web/commit/9474ae6767003a4f7aa42927ea7d15e214092948))
* feat: use Apple Music web catalog ([1d5e545](https://github.com/sdrpsps/beatprints-web/commit/1d5e545d2fa342b2cd4ebc6af05a52ffe3287dea))
* refactor(api): consolidate integration clients ([449bcbd](https://github.com/sdrpsps/beatprints-web/commit/449bcbd299129c95f43e9acf2acfed6f5a210ff0))
* fix(api): match lyrics across Chinese scripts ([b55bc96](https://github.com/sdrpsps/beatprints-web/commit/b55bc96d986d2f49af1b0d96b98f673edc7495e5))
* fix(web): update poster example descriptions ([7887354](https://github.com/sdrpsps/beatprints-web/commit/7887354a134c6e60c6952d522f52ae6d1e6916f3))
* fix(api): preserve remix identity and default lyrics ([5904bd3](https://github.com/sdrpsps/beatprints-web/commit/5904bd3b687978b4453711fff950f67eb4a388d4))

## [1.4.1](https://github.com/sdrpsps/beatprints-web/compare/v1.4.0...v1.4.1) (2026-11-12)


### Bug Fixes

* improve release notes and publishing workflow ([0181537](https://github.com/sdrpsps/beatprints-web/commit/0181537245d345c5ab0d51123fc7b35d7b96bead))
* **web:** improve release notes dialog layout ([f707a39](https://github.com/sdrpsps/beatprints-web/commit/f707a394a84c0ddd6bcc3d62bdb06ed482c62975))

## [1.4.0](https://github.com/sdrpsps/beatprints-web/compare/v1.3.2...v1.4.0) (2026-11-12)


### Features

* add configurable listening codes to posters ([92a28ba](https://github.com/sdrpsps/beatprints-web/commit/92a28bad250cfa0bed1840be6373fb5914c9260e))
* add listening codes and release notes for 1.4.0 ([8de035f](https://github.com/sdrpsps/beatprints-web/commit/8de035ff2407251c1c2fde79f037577c8012c813))
* aggregate localized release notes from pull requests ([a476e4f](https://github.com/sdrpsps/beatprints-web/commit/a476e4fbb93409f8899430ba507123ed848984a4))
* serve cached release notes through API ([c7aea47](https://github.com/sdrpsps/beatprints-web/commit/c7aea475b8f0a63685a375fca588d13b4b12089d))
* show GitHub release notes in app ([82f02fd](https://github.com/sdrpsps/beatprints-web/commit/82f02fd8be347d14f0255392f4c4f6593869b694))


### Bug Fixes

* render release notes as markdown ([642576b](https://github.com/sdrpsps/beatprints-web/commit/642576bb76b2a1bd587ca5f4510ca4ef73f08678))
* **web:** refine release notes presentation ([6407853](https://github.com/sdrpsps/beatprints-web/commit/640785311c269f77e0485029808f02f48213a021))

## [1.3.2](https://github.com/sdrpsps/beatprints-web/compare/v1.3.1...v1.3.2) (2026-10-02)


### Bug Fixes

* **web:** expose AI usage guide and API discovery ([1015758](https://github.com/sdrpsps/beatprints-web/commit/1015758acf75b0d630708023f5f5f63094309ec4))

## [1.3.1](https://github.com/sdrpsps/beatprints-web/compare/v1.3.0...v1.3.1) (2026-10-02)


### Bug Fixes

* harden poster generation, history and cover downloads ([0913ae5](https://github.com/sdrpsps/beatprints-web/commit/0913ae58c64e5aa8909b8a9c84bf6410cf4d6802))
* harden poster generation, history and cover downloads ([fcd2c11](https://github.com/sdrpsps/beatprints-web/commit/fcd2c113ec8e6eb72253e2057dc11d90c07bf450))

## [1.3.0](https://github.com/sdrpsps/beatprints-web/compare/v1.2.1...v1.3.0) (2026-08-16)


### Features

* **web:** add image clipboard copy and web share utilities ([29e8703](https://github.com/sdrpsps/beatprints-web/commit/29e87038f679328984817df11dcdda554c924d50))
* **web:** add poster history drawer powered by IndexedDB with snapshot restore ([2f16fab](https://github.com/sdrpsps/beatprints-web/commit/2f16fab5325488535c369705afe59c380159ee38))
* **web:** add poster history drawer, Zustand migration, and studio optimizations ([a451466](https://github.com/sdrpsps/beatprints-web/commit/a45146698659cef0c3f1f6d58840e3b45c21b7a0))


### Bug Fixes

* **web:** align history drawer header controls and remove header studio anchor ([58b910f](https://github.com/sdrpsps/beatprints-web/commit/58b910f880d871ae9127408fb2e0a86f720655b6))


### Performance Improvements

* **web:** optimize bundle size with vendor chunk splitting ([71a827a](https://github.com/sdrpsps/beatprints-web/commit/71a827a6ca31fa3a8e6d8c191d1140859a82e9cb))


### Code Refactoring

* **web:** migrate state management to Zustand to eliminate global re-renders ([ef21bea](https://github.com/sdrpsps/beatprints-web/commit/ef21bea2c8cc5cfcb666dc0ea83b44f58875a430))
* **web:** standardize Tailwind v4 class names and resolve linter diagnostics ([fa0a8c3](https://github.com/sdrpsps/beatprints-web/commit/fa0a8c3205599c5dae9b3ae1d1095cc79a13c0ae))

## [1.2.1](https://github.com/sdrpsps/beatprints-web/compare/v1.2.0...v1.2.1) (2026-08-04)


### Code Refactoring

* **api:** decouple service and Spotify boundaries ([431c3c7](https://github.com/sdrpsps/beatprints-web/commit/431c3c7ec6e167794c691bbc4ce8200fe94b5fb4))
* **api:** decouple service and Spotify boundaries ([e9bc5ab](https://github.com/sdrpsps/beatprints-web/commit/e9bc5ab47e7baf2385b461db935af46384fb9867))

## [1.2.0](https://github.com/sdrpsps/beatprints-web/compare/v1.1.2...v1.2.0) (2026-08-03)


### Features

* add QQ and NetEase catalog sources ([7b0d264](https://github.com/sdrpsps/beatprints-web/commit/7b0d264f4fca3482b80e827ffd8f78e92fc46a66))
* add QQ and NetEase music sources ([9ceb1fc](https://github.com/sdrpsps/beatprints-web/commit/9ceb1fcdf929e0175d17d4dc8d8b83699087c5a1))
* **api:** add NetEase and QQ Music lyrics sources ([f9b50eb](https://github.com/sdrpsps/beatprints-web/commit/f9b50ebfe1f246f2a1b597ce43573aa7d9237257))


### Bug Fixes

* enrich missing poster labels ([2ba55df](https://github.com/sdrpsps/beatprints-web/commit/2ba55df415faabb07f10a74d3cc9f1b4a6edf31f))
* localize integration display names ([08012fc](https://github.com/sdrpsps/beatprints-web/commit/08012fc38e02b01df57d286d539e27e5489c4796))
* match QQ albums without empty queries ([3a5f67a](https://github.com/sdrpsps/beatprints-web/commit/3a5f67a099ef994a57c16da559c490305304fdbe))
* preserve all album tracks in posters ([23f6fe2](https://github.com/sdrpsps/beatprints-web/commit/23f6fe2b05f0e203ff4b96b552a846fd8ab8416b))
* retain partial album title candidates ([5c4fd28](https://github.com/sdrpsps/beatprints-web/commit/5c4fd288c17e6c0f7e4ecb000ed2e9419f1f1815))
* **web:** order poster destinations explicitly ([07b3d65](https://github.com/sdrpsps/beatprints-web/commit/07b3d65559371f23a264f2f4b69ce9cd03ce6ea2))


### Code Refactoring

* **web:** manage integration sources with static registries ([3ed07dc](https://github.com/sdrpsps/beatprints-web/commit/3ed07dcce57979cc5d295b6d316606c18ee0a6c6))

## [1.1.2](https://github.com/sdrpsps/beatprints-web/compare/v1.1.1...v1.1.2) (2026-08-03)


### Bug Fixes

* initialize palette compatibility before integrations ([330171e](https://github.com/sdrpsps/beatprints-web/commit/330171e7371e8b3805d0fa91a32c5f84118c3dd7))
* initialize palette compatibility before integrations ([baf9418](https://github.com/sdrpsps/beatprints-web/commit/baf9418a07dee407a1d0615043c5de26c9f775d5))

## [1.1.1](https://github.com/sdrpsps/beatprints-web/compare/v1.1.0...v1.1.1) (2026-08-03)


### Bug Fixes

* remove unavailable lrcapi lyrics source ([80b6e58](https://github.com/sdrpsps/beatprints-web/commit/80b6e585fdab3ce72353dd8826a202f1f34d65fe))


### Code Refactoring

* make frontend music integrations pluggable ([054562c](https://github.com/sdrpsps/beatprints-web/commit/054562cddc106ed867ddd4f02217d87261df5383))
* make music integrations pluggable ([dbeab48](https://github.com/sdrpsps/beatprints-web/commit/dbeab487457753db22660155ef109812e598f213))
* modularize catalog integrations ([622ed11](https://github.com/sdrpsps/beatprints-web/commit/622ed11425062ee2d7050a8d87c2fe65910e990b))
* remove legacy rendering duplication ([f185577](https://github.com/sdrpsps/beatprints-web/commit/f185577c2ff13f39c19d699b58e17051f1d2697b))
* separate music integrations from services ([1f37ee4](https://github.com/sdrpsps/beatprints-web/commit/1f37ee40bd6ee3296a3e372b551c3cb94f3d9f7c))
* split backend orchestration and DTOs ([d5aee9c](https://github.com/sdrpsps/beatprints-web/commit/d5aee9cc0c23dc95fc23d9206721e9ad3020fd89))
* unify platform matching ([562c9eb](https://github.com/sdrpsps/beatprints-web/commit/562c9eb2828ce9437cbbb6c706c79f6071d162e5))

## [1.1.0](https://github.com/sdrpsps/beatprints-web/compare/v1.0.1...v1.1.0) (2026-07-31)


### Features

* **api:** add structured access logging ([23ed061](https://github.com/sdrpsps/beatprints-web/commit/23ed06122e717066a381353c272901babd370f2a))
* make track lyrics optional ([b186316](https://github.com/sdrpsps/beatprints-web/commit/b186316de676eb00179948917851f2e069c74cf8))

## [1.0.1](https://github.com/sdrpsps/beatprints-web/compare/v1.0.0...v1.0.1) (2026-07-31)


### Miscellaneous Chores

* release 1.0.1 ([b891bfc](https://github.com/sdrpsps/beatprints-web/commit/b891bfc4a8cdfac27e552732ad7dbdaabfc3ccb8))

## 1.0.0 (2026-07-31)


### Features

* add cross-platform music matching ([f68dccf](https://github.com/sdrpsps/beatprints-web/commit/f68dccf3e5d8d62670bec5b343dc80f0e177017b))
* add public music poster studio ([08bc309](https://github.com/sdrpsps/beatprints-web/commit/08bc3094a7f26275bd80b29a794809f19d77b126))
* add selectable platform QR codes to posters ([274f200](https://github.com/sdrpsps/beatprints-web/commit/274f2003864caca34034fa0a13da70d5df291bbf))
* auto-match Apple Music links ([dc40c9c](https://github.com/sdrpsps/beatprints-web/commit/dc40c9c13682fa43858218064b9dd8482b9f7823))
* initialize BeatPrints API monorepo ([c30a824](https://github.com/sdrpsps/beatprints-web/commit/c30a824ab845bdb0707c97d66c19ca1d9ef6390a))
* match Deezer releases to Spotify ([2ddbbc1](https://github.com/sdrpsps/beatprints-web/commit/2ddbbc1e0ca4c132bc5d67545c7f74b085c3dd93))
* render native Spotify Codes on posters ([5b706b1](https://github.com/sdrpsps/beatprints-web/commit/5b706b134dfec8238b38f439291cfece0b31fc5d))
* show album details in match cards ([c7982d1](https://github.com/sdrpsps/beatprints-web/commit/c7982d1d22384632667be54007d41188b9c4af4f))
* **web:** add multilingual interface ([78d86c9](https://github.com/sdrpsps/beatprints-web/commit/78d86c9b0b522a0ea17d8b91f6c35cb62aea16fa))
* **web:** initialize frontend design workflow ([03d0681](https://github.com/sdrpsps/beatprints-web/commit/03d06813d5da483916eb26b1d7d0136ff35cd1dc))


### Bug Fixes

* align Apple Music QR colors with Spotify ([e5faf8e](https://github.com/sdrpsps/beatprints-web/commit/e5faf8e23d3e135092bdcd9d25dd069bebd16ab9))
* **ci:** publish Docker images only from release tags ([5d894f3](https://github.com/sdrpsps/beatprints-web/commit/5d894f353bf1d73d0cda95661aa8601c66a98cbe))
* reduce container image size ([afd4eca](https://github.com/sdrpsps/beatprints-web/commit/afd4ecaedb25b6dd8c2e8eea6e4724ed6f76e8a1))
* slim runtime image and remove OpenCV dependency ([0a0e082](https://github.com/sdrpsps/beatprints-web/commit/0a0e0823faf2114b4f0f4ff15f95ab36c84ccef9))
* support unicode poster filenames ([25d99ee](https://github.com/sdrpsps/beatprints-web/commit/25d99ee2fc3a53e901329c1709ab292b95446e79))
* use BeatPrints logo in header ([2aaf442](https://github.com/sdrpsps/beatprints-web/commit/2aaf442b0eddbef423822bfd3b0406f9993a0d07))
* use official PyPI for Docker builds ([4099779](https://github.com/sdrpsps/beatprints-web/commit/40997798ded8709f94bd4dd8d73f08f1fa2ab81c))
* **web:** preserve scroll position when switching poster type ([64bc263](https://github.com/sdrpsps/beatprints-web/commit/64bc263909e5c1119b18088efb43504ee332d541))
* **web:** smooth poster loading transition ([449c6d3](https://github.com/sdrpsps/beatprints-web/commit/449c6d308c374156f15a145ed75fd68185810404))


### Performance Improvements

* speed up poster generation ([2a390d1](https://github.com/sdrpsps/beatprints-web/commit/2a390d12bff7977d691ea14a18a9401aa92eabc1))
