# Tournament system – combination matrix

| Size | Count |
|---|---|
| Combinations | 222 |
| valid (cores) | 64 |
| invalid | 158 |
| Layer A (cores × boundary counts) | 380 |
| Short version (layer A, 2^n and 2^n+1) | 123 |
| Layer B (pairwise) | 460 |
| Layer C (triples, nightly) | 2541 |

## Combinations

| Core | Mode | Setup | Preliminary | Source | Main stage | valid | Form | Pair rule | Reason | Participant counts (layer A) |
|---|---|---|---|---|---|---|---|---|---|---|
| `duel-plan-se` | duel | plan | – | builder | se | yes | yes | can be created |  | 2, 3, 7, 8 |
| `duel-plan-se-se` | duel | plan | se | builder | se | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-de-se` | duel | plan | de | builder | se | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-groups-se` | duel | plan | groups | builder | se | yes | yes | can be created |  | 2, 3, 7, 8, 9, 11, 12, 16 |
| `duel-plan-league-se` | duel | plan | league | builder | se | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-swiss-se` | duel | plan | swiss | builder | se | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-plan-ffasimple-se` | duel | plan | ffasimple | builder | se | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-ffase-se` | duel | plan | ffase | builder | se | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-fo2-se` | duel | plan | fo2 | builder | se | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-de` | duel | plan | – | builder | de | yes | yes | can be created |  | 2, 3, 7, 8 |
| `duel-plan-se-de` | duel | plan | se | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-de-de` | duel | plan | de | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-groups-de` | duel | plan | groups | builder | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 11, 12, 16 |
| `duel-plan-league-de` | duel | plan | league | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-swiss-de` | duel | plan | swiss | builder | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-plan-ffasimple-de` | duel | plan | ffasimple | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-ffase-de` | duel | plan | ffase | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-fo2-de` | duel | plan | fo2 | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-dgf` | duel | plan | – | builder | de | yes | yes | can be created |  | 2, 3, 7, 8 |
| `duel-plan-se-dgf` | duel | plan | se | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-de-dgf` | duel | plan | de | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-groups-dgf` | duel | plan | groups | builder | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 11, 12, 16 |
| `duel-plan-league-dgf` | duel | plan | league | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-swiss-dgf` | duel | plan | swiss | builder | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-plan-ffasimple-dgf` | duel | plan | ffasimple | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-ffase-dgf` | duel | plan | ffase | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-fo2-dgf` | duel | plan | fo2 | builder | de | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `duel-plan-groups` | duel | plan | – | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-se-groups` | duel | plan | se | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-de-groups` | duel | plan | de | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-groups-groups` | duel | plan | groups | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-league-groups` | duel | plan | league | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-swiss-groups` | duel | plan | swiss | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffasimple-groups` | duel | plan | ffasimple | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffase-groups` | duel | plan | ffase | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-fo2-groups` | duel | plan | fo2 | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-league` | duel | plan | – | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-se-league` | duel | plan | se | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-de-league` | duel | plan | de | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-groups-league` | duel | plan | groups | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-league-league` | duel | plan | league | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-swiss-league` | duel | plan | swiss | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffasimple-league` | duel | plan | ffasimple | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffase-league` | duel | plan | ffase | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-fo2-league` | duel | plan | fo2 | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-swiss` | duel | plan | – | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-se-swiss` | duel | plan | se | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-de-swiss` | duel | plan | de | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-groups-swiss` | duel | plan | groups | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-league-swiss` | duel | plan | league | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-swiss-swiss` | duel | plan | swiss | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffasimple-swiss` | duel | plan | ffasimple | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffase-swiss` | duel | plan | ffase | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-fo2-swiss` | duel | plan | fo2 | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffasimple` | duel | plan | – | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-se-ffasimple` | duel | plan | se | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-de-ffasimple` | duel | plan | de | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-groups-ffasimple` | duel | plan | groups | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-league-ffasimple` | duel | plan | league | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-swiss-ffasimple` | duel | plan | swiss | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffasimple-ffasimple` | duel | plan | ffasimple | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffase-ffasimple` | duel | plan | ffase | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-fo2-ffasimple` | duel | plan | fo2 | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffase` | duel | plan | – | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-se-ffase` | duel | plan | se | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-de-ffase` | duel | plan | de | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-groups-ffase` | duel | plan | groups | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-league-ffase` | duel | plan | league | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-swiss-ffase` | duel | plan | swiss | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffasimple-ffase` | duel | plan | ffasimple | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffase-ffase` | duel | plan | ffase | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-fo2-ffase` | duel | plan | fo2 | builder | ffase | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-fo2` | duel | plan | – | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-se-fo2` | duel | plan | se | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-de-fo2` | duel | plan | de | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-groups-fo2` | duel | plan | groups | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-league-fo2` | duel | plan | league | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-swiss-fo2` | duel | plan | swiss | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffasimple-fo2` | duel | plan | ffasimple | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-ffase-fo2` | duel | plan | ffase | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `duel-plan-fo2-fo2` | duel | plan | fo2 | builder | fo2 | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se` | ffa | plan | – | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se-se` | ffa | plan | se | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de-se` | ffa | plan | de | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups-se` | ffa | plan | groups | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league-se` | ffa | plan | league | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss-se` | ffa | plan | swiss | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple-se` | ffa | plan | ffasimple | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase-se` | ffa | plan | ffase | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-fo2-se` | ffa | plan | fo2 | builder | se | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de` | ffa | plan | – | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se-de` | ffa | plan | se | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de-de` | ffa | plan | de | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups-de` | ffa | plan | groups | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league-de` | ffa | plan | league | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss-de` | ffa | plan | swiss | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple-de` | ffa | plan | ffasimple | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase-de` | ffa | plan | ffase | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-fo2-de` | ffa | plan | fo2 | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-dgf` | ffa | plan | – | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se-dgf` | ffa | plan | se | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de-dgf` | ffa | plan | de | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups-dgf` | ffa | plan | groups | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league-dgf` | ffa | plan | league | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss-dgf` | ffa | plan | swiss | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple-dgf` | ffa | plan | ffasimple | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase-dgf` | ffa | plan | ffase | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-fo2-dgf` | ffa | plan | fo2 | builder | de | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups` | ffa | plan | – | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se-groups` | ffa | plan | se | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de-groups` | ffa | plan | de | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups-groups` | ffa | plan | groups | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league-groups` | ffa | plan | league | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss-groups` | ffa | plan | swiss | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple-groups` | ffa | plan | ffasimple | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase-groups` | ffa | plan | ffase | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-fo2-groups` | ffa | plan | fo2 | builder | groups | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league` | ffa | plan | – | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se-league` | ffa | plan | se | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de-league` | ffa | plan | de | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups-league` | ffa | plan | groups | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league-league` | ffa | plan | league | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss-league` | ffa | plan | swiss | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple-league` | ffa | plan | ffasimple | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase-league` | ffa | plan | ffase | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-fo2-league` | ffa | plan | fo2 | builder | league | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss` | ffa | plan | – | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se-swiss` | ffa | plan | se | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de-swiss` | ffa | plan | de | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups-swiss` | ffa | plan | groups | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league-swiss` | ffa | plan | league | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss-swiss` | ffa | plan | swiss | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple-swiss` | ffa | plan | ffasimple | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase-swiss` | ffa | plan | ffase | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-fo2-swiss` | ffa | plan | fo2 | builder | swiss | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple` | ffa | plan | – | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-se-ffasimple` | ffa | plan | se | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-de-ffasimple` | ffa | plan | de | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-groups-ffasimple` | ffa | plan | groups | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-league-ffasimple` | ffa | plan | league | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-swiss-ffasimple` | ffa | plan | swiss | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffasimple-ffasimple` | ffa | plan | ffasimple | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase-ffasimple` | ffa | plan | ffase | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-fo2-ffasimple` | ffa | plan | fo2 | builder | ffasimple | no | no (service only) |  | This main stage type is not supported by the templates. |  |
| `ffa-plan-ffase` | ffa | plan | – | builder | ffase | yes | yes | can be created |  | 2, 3, 7, 8 |
| `ffa-plan-se-ffase` | ffa | plan | se | builder | ffase | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `ffa-plan-de-ffase` | ffa | plan | de | builder | ffase | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `ffa-plan-groups-ffase` | ffa | plan | groups | builder | ffase | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `ffa-plan-league-ffase` | ffa | plan | league | builder | ffase | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `ffa-plan-swiss-ffase` | ffa | plan | swiss | builder | ffase | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `ffa-plan-ffasimple-ffase` | ffa | plan | ffasimple | builder | ffase | no | no (service only) |  | This preliminary round type is not supported by the templates. |  |
| `ffa-plan-ffase-ffase` | ffa | plan | ffase | builder | ffase | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-plan-fo2-ffase` | ffa | plan | fo2 | builder | ffase | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-fo2` | ffa | plan | – | builder | fo2 | yes | yes | can be created |  | 2, 3, 7, 8 |
| `ffa-plan-se-fo2` | ffa | plan | se | builder | fo2 | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-de-fo2` | ffa | plan | de | builder | fo2 | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-groups-fo2` | ffa | plan | groups | builder | fo2 | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-league-fo2` | ffa | plan | league | builder | fo2 | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-swiss-fo2` | ffa | plan | swiss | builder | fo2 | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-ffasimple-fo2` | ffa | plan | ffasimple | builder | fo2 | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-ffase-fo2` | ffa | plan | ffase | builder | fo2 | no | no (service only) |  | In a template, FlatOut 2 cannot be combined with another type of stage. |  |
| `ffa-plan-fo2-fo2` | ffa | plan | fo2 | builder | fo2 | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand1-se` | duel | hand1 | – | field | se | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand1-de` | duel | hand1 | – | field | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand1-dgf` | duel | hand1 | – | field | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand1-groups` | duel | hand1 | – | field | groups | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand1-league` | duel | hand1 | – | field | league | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand1-swiss` | duel | hand1 | – | field | swiss | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand1-ffasimple` | duel | hand1 | – | field | ffasimple | no | yes |  | The stage type does not fit the tournament mode. |  |
| `duel-hand1-ffase` | duel | hand1 | – | field | ffase | no | yes |  | The stage type does not fit the tournament mode. |  |
| `duel-hand1-fo2` | duel | hand1 | – | field | fo2 | no | yes |  | The stage type does not fit the tournament mode. |  |
| `ffa-hand1-se` | ffa | hand1 | – | field | se | no | yes |  | The stage type does not fit the tournament mode. |  |
| `ffa-hand1-de` | ffa | hand1 | – | field | de | no | yes |  | The stage type does not fit the tournament mode. |  |
| `ffa-hand1-dgf` | ffa | hand1 | – | field | de | no | yes |  | The stage type does not fit the tournament mode. |  |
| `ffa-hand1-groups` | ffa | hand1 | – | field | groups | no | yes |  | The stage type does not fit the tournament mode. |  |
| `ffa-hand1-league` | ffa | hand1 | – | field | league | no | yes |  | The stage type does not fit the tournament mode. |  |
| `ffa-hand1-swiss` | ffa | hand1 | – | field | swiss | no | yes |  | The stage type does not fit the tournament mode. |  |
| `ffa-hand1-ffasimple` | ffa | hand1 | – | field | ffasimple | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand1-ffase` | ffa | hand1 | – | field | ffase | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand1-fo2` | ffa | hand1 | – | field | fo2 | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-de-perstage-de` | duel | hand2 | de | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-de-perstage-dgf` | duel | hand2 | de | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-de-perstage-se` | duel | hand2 | de | per_stage | se | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-dgf-perstage-de` | duel | hand2 | de | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-dgf-perstage-dgf` | duel | hand2 | de | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-dgf-perstage-se` | duel | hand2 | de | per_stage | se | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-league-perstage-de` | duel | hand2 | league | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-league-perstage-dgf` | duel | hand2 | league | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-league-perstage-se` | duel | hand2 | league | per_stage | se | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-perstage-de` | duel | hand2 | groups | per_stage | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-perstage-dgf` | duel | hand2 | groups | per_stage | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-perstage-league` | duel | hand2 | groups | per_stage | league | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-perstage-se` | duel | hand2 | groups | per_stage | se | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-pergroup-de` | duel | hand2 | groups | per_group | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-pergroup-dgf` | duel | hand2 | groups | per_group | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-pergroup-league` | duel | hand2 | groups | per_group | league | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-groups-pergroup-se` | duel | hand2 | groups | per_group | se | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-se-perstage-de` | duel | hand2 | se | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-se-perstage-dgf` | duel | hand2 | se | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-se-perstage-se` | duel | hand2 | se | per_stage | se | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-swiss-perstage-de` | duel | hand2 | swiss | per_stage | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-swiss-perstage-dgf` | duel | hand2 | swiss | per_stage | de | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-hand2-swiss-perstage-se` | duel | hand2 | swiss | per_stage | se | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-fo2-perstage-fo2` | ffa | hand2 | fo2 | per_stage | fo2 | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-fo2-perstage-ffasimple` | ffa | hand2 | fo2 | per_stage | ffasimple | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-fo2-perstage-ffase` | ffa | hand2 | fo2 | per_stage | ffase | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-fo2-permatch-fo2` | ffa | hand2 | fo2 | per_match | fo2 | yes | no (service only) | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-fo2-permatch-ffasimple` | ffa | hand2 | fo2 | per_match | ffasimple | yes | no (service only) | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-fo2-permatch-ffase` | ffa | hand2 | fo2 | per_match | ffase | yes | no (service only) | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffasimple-perstage-fo2` | ffa | hand2 | ffasimple | per_stage | fo2 | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffasimple-perstage-ffasimple` | ffa | hand2 | ffasimple | per_stage | ffasimple | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffasimple-perstage-ffase` | ffa | hand2 | ffasimple | per_stage | ffase | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffase-perstage-fo2` | ffa | hand2 | ffase | per_stage | fo2 | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffase-perstage-ffasimple` | ffa | hand2 | ffase | per_stage | ffasimple | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffase-perstage-ffase` | ffa | hand2 | ffase | per_stage | ffase | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffase-permatch-fo2` | ffa | hand2 | ffase | per_match | fo2 | yes | no (service only) | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffase-permatch-ffasimple` | ffa | hand2 | ffase | per_match | ffasimple | yes | no (service only) | can be created |  | 2, 3, 7, 8, 9, 16 |
| `ffa-hand2-ffase-permatch-ffase` | ffa | hand2 | ffase | per_match | ffase | yes | no (service only) | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-multi-se-se-perstage-se` | duel | multi | se + se | per_stage | se | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `duel-multi-groups-groups-perstage-se` | duel | multi | groups + groups | per_stage | se | yes | yes | can be created |  | 2, 3, 7, 8, 9, 16 |
| `duel-multi-se-swiss-perstage-de` | duel | multi | se + swiss | per_stage | de | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |
| `ffa-multi-ffasimple-ffasimple-perstage-ffase` | ffa | multi | ffasimple + ffasimple | per_stage | ffase | yes | yes | existing only |  | 2, 3, 7, 8, 9, 16 |

## Known violations (xfail)


## Measured (cases per finding, time per layer)

Full run of 2026-12-23, 8 processes, 5222 s wall time.

| Layer | Tests | Test time (s, summed) |
|---|---|---|
| A | 3618 | 7093 |
| B | 4248 | 19925 |
| other | 1023 | 1987 |
| state tables (actions) | 4228 | 3115 |
| state tables (pages) | 649 | 720 |
| permissions | 1331 | 749 |
| team modes | 20 | 2139 |

| Finding | xfailed cases |
|---|---|
