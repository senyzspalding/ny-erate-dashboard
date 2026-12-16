# NYSED library directory vs. E-rate (USAC) records

Generated 2026-12-11 by `tools/nysed_vs_erate.py`. The NYSED directory is the NYS Library's [Find Your Public Library](https://nysl.nysed.gov/find-your-public-library) (762 libraries, retrieved 2026-12-11). E-rate records are USAC's entity data (opendata.usac.org, dataset 7i5i-83qf).

**The dashboard treats NYSED as the official record.** Where the two disagree, the dashboard follows the directory for a library's public library system and county. "Requested" is the E-rate amount the BEN requested on Form 471s from FY2017 on.

## 1. County differs (11)

The directory gives a different county than USAC's address for the BEN (USAC's county comes from the entity's ZIP code, so a ZIP that crosses a county line can land in the wrong one). Councils follow county, so the council can change too.

| Library | BEN | USAC city / ZIP | USAC county | NYSED county | Council (USAC → dashboard) | Requested |
|---|---|---|---|---|---|---|
| Town Of Collins Public Library | 124778 | Collins 14034 | Erie | **Cattaraugus** | WNYLRC → WNYLRC | – |
| Earlville Free Library | 124517 | Earlville 13332 | Madison | **Chenango** | CLRC → SCRLC ⚠ | $100 |
| Au Sable Forks Free Library | 124342 | Au Sable Forks 12912 | Essex | **Clinton** | NNYLN → NNYLN | $4,791 |
| Wells Memorial Library | 124381 | Upper Jay 12987 | Essex | **Clinton** | NNYLN → NNYLN | – |
| Northville Public Library | 124097 | Northville 12134 | Saratoga | **Fulton** | CDLC → CDLC | – |
| Bridgewater Free Library | 124499 | Bridgewater 13313 | Oneida | **Herkimer** | CLRC → CLRC | $127 |
| Osceola Public Library | 199423 | Camden 13316 | Oneida | **Lewis** | CLRC → NNYLN ⚠ | $13,448 |
| Belmont Literary And Historical Society Free Library | 125080 | Belmont 14813 | Allegany | **Livingston** | SCRLC → RRLC ⚠ | – |
| Margaret Reaney Mem Library | 124579 | St Johnsville 13452 | Fulton | **Montgomery** | CDLC → CDLC | – |
| Gorham Free Library | 124904 | Gorham 14461 | Ontario | **Orange** | RRLC → SENYLRC ⚠ | – |
| Fair Haven Public Library | 124420 | Fair Haven 13064 | Cayuga | **Wayne** | SCRLC → RRLC ⚠ | – |

## 2. Public library system differs (8)

The directory's system differs from the system implied by USAC's data: the system for USAC's county, or the system of the library's USAC parent entity.

| Library | BEN | NYSED system (used) | E-rate data implies | Requested |
|---|---|---|---|---|
| Arcade Free Library | 124767 | **Chautauqua-Cattaraugus Library System** | USAC parent Owwl Library System (124884) → OWWL Library System | – |
| Town Of Collins Public Library | 124778 | **Chautauqua-Cattaraugus Library System** | USAC county (Erie) → Buffalo & Erie County Public Library; USAC parent Buffalo And Erie County Public Library (124851) → Buffalo & Erie County Public Library | – |
| Northville Public Library | 124097 | **Mohawk Valley Library System** | USAC county (Saratoga) → Southern Adirondack Library System | – |
| Lima Public Library | 124919 | **Monroe County Library System** | USAC parent Owwl Library System (124884) → OWWL Library System | – |
| Osceola Public Library | 199423 | **North Country Library System** | USAC county (Oneida) → Mid York Library System | $13,448 |
| Belmont Literary And Historical Society Free Library | 125080 | **OWWL Library System** | USAC county (Allegany) → Southern Tier Library System; USAC parent Southern Tier Library System (125132) → Southern Tier Library System | – |
| Fair Haven Public Library | 124420 | **OWWL Library System** | USAC county (Cayuga) → Finger Lakes Library System; USAC parent Finger Lakes Library System (125103) → Finger Lakes Library System | – |
| Gorham Free Library | 124904 | **Ramapo Catskill Library System** | USAC county (Ontario) → OWWL Library System; USAC parent Owwl Library System (124884) → OWWL Library System | – |

## 3. In the NYSED directory, no E-rate entity found (6)

No USAC BEN could be matched by name, county, ZIP or city, so most likely they have never registered for E-rate. A few may be registered under a quite different name; if you know the BEN, add it to `data/library_system_members.csv`.

| Library | Address | County | NYSED system |
|---|---|---|---|
| Hammond Library Of Crown Point | 2732 Main Street, Crown Point, 12928 | Essex | Clinton-Essex-Franklin Library System |
| Otselic Valley Public Library | 125 County Rd 13A, South Otselic, 13155 | Chenango | Four County Library System |
| Byron-Bergen Public Library | 13 South Lake St, Bergen, 14416 | Genesee | Nioga Library System |
| Hepburn Library Of Lisbon | 6899 County Route 10, Lisbon, 13658 | Saint Lawrence | North Country Library System |
| Woodbury Public Library | 16 County Route 105, Highland Mills, 10930 | Orange | Ramapo Catskill Library System |
| Hillview Free Library | 3717 Lake Shore Drive, Diamond Point, 12824 | Warren | Southern Adirondack Library System |

## 4. E-rate libraries not in the NYSED directory (221; 28 have requested funding)

USAC entities typed Library or Library System that aren't matched to a directory library and aren't a branch of one. Most are system headquarters, academic, school, special or religious libraries, or duplicate or old BENs. The dashboard puts these by county or, for special libraries, under "Independent (special library)". This table lists the ones with funding requests.

| Entity | BEN | USAC type | County | Dashboard system | Requested |
|---|---|---|---|---|---|
| Chautauqua Cattaraugus Lib Sys | 124999 | Library System | Chautauqua | Chautauqua-Cattaraugus Library System | $5,504,569 |
| Monroe County Library System | 124984 | Library System | Monroe | Monroe County Library System | $3,361,370 |
| Southern Tier Library System | 125132 | Library System | Steuben | Southern Tier Library System | $2,874,596 |
| Owwl Library System | 124884 | Library System | Ontario | OWWL Library System | $1,232,948 |
| Onondaga County Public Library (Library System) | 124478 | Library System | Onondaga | Onondaga County Public Library | $1,111,078 |
| National Society For Hebrew Day Schools  Torah Umesorah | 17029352 | Library | Kings | Independent (special library) | $888,488 |
| Center For Jewish History | 199890 | Library | New York | Independent (special library) | $861,261 |
| Chabad.Org | 16063169 | Library System | Kings | Independent (special library) | $503,815 |
| Museum Of Jewish Heritage | 17014254 | Library | New York | Independent (special library) | $392,443 |
| New Rochelle Public Library System | 17020461 | Library System | Westchester | Westchester Library System | $371,131 |
| Westchester Library System | 123641 | Library | Westchester | Westchester Library System | $240,268 |
| Jewish Educational Media | 16057826 | Library System | Kings | Independent (special library) | $139,360 |
| The New York Botanical Garden | 17006025 | Library | Bronx | Independent (special library) | $105,474 |
| Mid-Hudson Library | 124256 | Library | Dutchess | Mid-Hudson Library System | $84,821 |
| Torah Umesorah | 16074693 | Library System | Kings | Independent (special library) | $84,200 |
| Nioga Library System | 124810 | Library | Niagara | Nioga Library System | $70,634 |
| Mid-York Library System | 124606 | Library System | Oneida | Mid York Library System | $64,725 |
| Ny Metro Ref/Rsrch Lib Agency | 123596 | Library | New York | Metropolitan New York Library Council | $53,811 |
| Southeastern New York Library Resources Council | 16020572 | Library | Ulster | Southeastern New York Library Resources Council | $44,928 |
| Western Ny Lib Rsrcs Council | 124860 | Library | Erie | Western New York Library Resources Council | $42,378 |
| Childrens Museum Of Manhattan | 17048169 | Library | New York | Independent (special library) | $39,337 |
| South Central Regional Library Council | 125105 | Library | Tompkins | South Central Regional Library Council | $14,438 |
| Rochester Reg Library Council | 124899 | Library | Monroe | Rochester Regional Library Council | $13,559 |
| North Country Library System | 124608 | Library | Jefferson | North Country Library System | $5,024 |
| Long Island Lib Rsrcs Council | 123980 | Library | Suffolk | Long Island Library Resources Council | $4,710 |
| Upper Hudson Library System | 124149 | Library | Albany | Upper Hudson Library System | $2,286 |
| Nassau Library System | 123834 | Library | Nassau | Nassau Library System | $1,872 |
| Clinton-Essex-Franklin Lib Sys | 124339 | Library | Clinton | Clinton-Essex-Franklin Library System | $983 |

## 5. One directory library, several E-rate BENs (56)

USAC has more than one entity for the same library (often a main building, a branch, or an old registration). All are assigned to the library's system.

| NYSED library | System | E-rate BENs (requested) |
|---|---|---|
| Brooklyn Public Library | Brooklyn Public Library | 17010862 Brooklyn Public Library (–); 123803 Brooklyn Public Library ($7,294,945) |
| Ahira Hall Memorial Library | Chautauqua-Cattaraugus Library System | 125014 Ahira Hall Memorial Library (–); 16061155 Ahira Hall Memorial Library (–) |
| Lamont Memorial Free Library | Finger Lakes Library System | 124437 Lamont Memorial Free Library (–); 170024 Lamont Memorial Free Library (–) |
| Huntington Memorial Library | Four County Library System | 17051922 Huntington Memorial Library (–); 124732 Huntington Memorial Library (–) |
| Sidney Memorial Public Library | Four County Library System | 124739 Sidney Memorial Pub Lib ($810); 17011384 Sidney Memorial Public Library (–) |
| Dover Plains Library | Mid-Hudson Library System | 17030649 Dover Plains Library Association (–); 124204 Dover Plains Public Library ($12,336) |
| Grinnell Public Library District | Mid-Hudson Library System | 124254 Grinnell Library Association (–); 16080461 Grinnell Public Library District (–) |
| Stanford Free Library | Mid-Hudson Library System | 17021829 Stanford Free Library (–); 124249 Stanford Free Library ($15,889) |
| Queens Borough Public Library | Queens Borough Public Library | 123813 Queens Borough Public Library ($8,825,483); 17008231 Queens Borough Public Library-Main Branch (–) |
| Cornwall Public Library | Ramapo Catskill Library System | 13905 Cornwall Branch Library (–); 124203 Cornwall Public Library (–) |
| Livingston Manor-Roscoe Library | Ramapo Catskill Library System | 124281 Roscoe Free Library (–); 17050838 Livingston Manor Free Library System (–); 124277 Livingston Manor Free Library (–) |
| Newburgh Free Library | Ramapo Catskill Library System | 124227 Newburgh Free Library ($497,062); 17047094 Newburgh Free Library - Main (–) |
| Crandall Public Library | Southern Adirondack Library System | 124283 Crandall Public Library ($992); 17009708 Crandall Public Library- Main Branch (–) |
| Saratoga Springs Public Library | Southern Adirondack Library System | 124324 Saratoga Springs Pub Library (–); 17029313 Saratoga Springs Public Library (–) |
| Bayport-Blue Point Public Library | Suffolk Cooperative Library System | 123898 Bayport-Blue Point Pub Library (–); 17029295 Bayport-Blue Point Public Library (–) |
| Brentwood Public Library | Suffolk Cooperative Library System | 123901 Brentwood Public Library ($17,516); 17004267 Brentwood Public Library (–) |
| Commack Public Library District | Suffolk Cooperative Library System | 13011 Commack Branch Library (–); 123912 Commack Public Library (–) |
| Half Hollow Hills Community Public Library | Suffolk Cooperative Library System | 123931 Half Hollow Hills Community Library (–); 17011253 Half Hollow Hills Main Branch (–) |
| Huntington Public Library | Suffolk Cooperative Library System | 17026247 Huntington Main Branch (–); 123928 Huntington Public Library (–); 17026248 Huntington Public Library (–) |
| Middle Country Public Library | Suffolk Cooperative Library System | 17011254 Middle Country Main Branch (–); 123906 Middle Country Public Library (–) |
| Northport Public Library | Suffolk Cooperative Library System | 17002877 Northport Branch Public Library (–); 123952 Northport Public Library ($69,925) |
| Patchogue-Medford Library | Suffolk Cooperative Library System | 123958 Patchogue-Medford Library (–); 17031511 Patchogue-Medford Library (–); 17031512 Patchogue-Medford Main Branch (–) |
| South Huntington Public Library | Suffolk Cooperative Library System | 17011182 South Huntington Public Library (–); 123933 South Huntington Public Library (–); 146315 South Huntington Public Library (–) |
| Albany Public Library | Upper Hudson Library System | 124151 Albany Public Library ($392,115); 17006806 Albany Public Library (Main Branch) (–) |
| Berlin Free Town Library | Upper Hudson Library System | 17000424 Berlin Free Town Library (–); 124044 Berlin Free Town Library ($321) |
| Berne Public Library | Upper Hudson Library System | 17000425 Berne Public Library (–); 124045 Berne Public Library ($104) |
| Bethlehem Public Library | Upper Hudson Library System | 124063 Bethlehem Public Library (–); 17000428 Bethlehem Public Library (–) |
| Brunswick Community Library | Upper Hudson Library System | 185522 Brunswick Community Library (–); 17000452 Brunswick Community Library (–) |
| Castleton Public Library | Upper Hudson Library System | 124051 Castleton Public Library (–); 17000426 Castleton Public Library (–) |
| Cheney Library | Upper Hudson Library System | 124080 Cheney Library ($66); 17000431 Cheney Library (–) |
| Cohoes Public Library | Upper Hudson Library System | 17000427 Cohoes Public Library (–); 124058 Cohoes Public Library ($593) |
| East Greenbush Community Library | Upper Hudson Library System | 17000435 East Greenbush Community Library (–); 124104 East Greenbush Community Library (–) |
| Grafton Community Library | Upper Hudson Library System | 124075 Grafton Community Library (–); 17000429 Grafton Community Library (–) |
| Guilderland Public Library | Upper Hudson Library System | 124079 Guilderland Public Library (–); 17000430 Guilderland Public Library (–) |
| Menands Public Library | Upper Hudson Library System | 17000444 Menands Public Library (–); 124144 Menands Public Library (–) |
| Nassau Free Library | Upper Hudson Library System | 17000432 Nassau Free Library (–); 124093 Nassau Free Library (–) |
| North Greenbush Public Library | Upper Hudson Library System | 17000443 North Greenbush Public Library (–); 124140 North Greenbush Public Library (–) |
| Petersburgh Public Library | Upper Hudson Library System | 124099 Petersburgh Public Library ($139); 17000433 Petersburgh Public Library (–) |
| Poestenkill Library | Upper Hudson Library System | 17000456 Poestenkill Library (–); 194854 Poestenkill Library (–) |
| Rcs Community Library | Upper Hudson Library System | 185367 Rcs Community Library ($162); 17000448 Rcs Community Library (–) |
| Rensselaer Public Library | Upper Hudson Library System | 124102 Rensselaer Public Library ($522); 17000434 Rensselaer Public Library (–) |
| Rensselaerville Public Library | Upper Hudson Library System | 17000436 Rensselaerville Library (–); 124105 Rensselaerville Library (–) |
| Sand Lake Town Library | Upper Hudson Library System | 184815 Sand Lake Town Library (–); 17000447 Sand Lake Town Library (–) |
| Stephentown Memorial Library | Upper Hudson Library System | 17000438 Stephentown Memorial Library (–); 124117 Stephentown Memorial Library ($179) |
| Town Of Westerlo Public Library | Upper Hudson Library System | 17000454 Westerlo Public Library (–); 187600 Westerlo Public Library ($49) |
| Troy Public Library | Upper Hudson Library System | 124120 Troy Public Library ($417); 17000439 Troy Public Library (–) |
| Valley Falls Free Library | Upper Hudson Library System | 124128 Valley Falls Free Library (–); 17000440 Valley Falls Free Library (–) |
| Voorheesville Public Library | Upper Hudson Library System | 124130 Voorheesville Public Library (–); 17000441 Voorheesville Public Library (–) |
| Watervliet Public Library | Upper Hudson Library System | 124135 Watervliet Public Library (–); 17000442 Watervliet Public Library (–) |
| William K Sanford Town Library | Upper Hudson Library System | 124152 William K Sanford Town Library (–); 17000445 William K Sanford Town Library (–) |
| Harrison Public Library | Westchester Library System | 17020371 Harrison Main Branch Library (–); 123644 Harrison Public Library (–) |
| Irvington Pub Lib Guiteau Foundation | Westchester Library System | 123648 Irvington Public Library (–); 16080253 Village Of Irvington Library (–) |
| Mount Pleasant Public Library | Westchester Library System | 123673 Mount Pleasant Public Library (–); 17020377 Mount Pleasant Public Library  Main Branch (–) |
| Rye Free Reading Room | Westchester Library System | 123683 Rye Free Reading Room (–); 17020381 Rye Free Reading Room  Main Branch (–) |
| Town Of Pelham Public Library | Westchester Library System | 123715 Pelham Public Library (–); 175764 Town Of Pelham Public Library (–) |
| Yonkers Public Library | Westchester Library System | 123702 Yonkers Public Library ($480,177); 17006763 Yonkers Public Library Main Branch (–) |

## 6. Names differ (85)

Matched on ZIP, city or a close name rather than the same name. A wrong match here would put a BEN in the wrong system, so these are checked by hand: 85 of 85 verified (Verified column).

| NYSED name | E-rate name | BEN | How matched | Verified |
|---|---|---|---|---|
| Alice Curtis Desmond & Hamilton Fish Lib | Desmond-Fish Library, Garrison | 148948 | city | user 2026-12-11 |
| Almond Twentieth Century Club Library | Twentieth Century Club Library | 125070 | zip+fuzzy 0.86 | user 2026-12-11 |
| Annie Porter Ainsworth Memorial Library | Annie P. Ainsworth Memorial Library | 124463 | zip+fuzzy 0.87 | user 2026-12-11 |
| Arvilla E. Diver Memorial Library | Arvilla E Diver Mem Library | 124108 | zip+fuzzy 0.90 | user 2026-12-11 |
| Ausable Forks Free Library | Au Sable Forks Free Library | 124342 | zip_any_county 0.96 | user 2026-12-11 |
| Ballston Community Public Library | Burnt Hills-Ballston Lake Lib | 124048 | city | user 2026-12-11 |
| Belden Noble Memorial Library Of Essex | Belden-Noble Memorial Library | 124357 | zip+fuzzy 0.80 | user 2026-12-11 |
| Belleville Philomathean Free Library | Philomathean Free Library | 124617 | zip+fuzzy 0.69 | user 2026-12-11 |
| Blodgett Memorial Library District Of Fishkill | Blodgett Memorial Library | 124206 | zip+fuzzy 0.64 | user 2026-12-11 |
| Bridgewater Free Library | Bridgewater Free Library | 124499 | zip_any_county 1.00 | user 2026-12-11 |
| Canajoharie Library And Art Gallery | Canajoharie Public Library | 124505 | zip+fuzzy 0.65 | user 2026-12-11 |
| Chappaqua Central Sch Dist P L | Chappaqua Library | 123631 | zip+fuzzy 0.82 | user 2026-12-11 |
| Chemung County Library District | Steele Memorial Library | 125133 | manual | user 2026-12-11 |
| Cold Spring Harbor Village Improvement Society Library | Cold Spring Harbor Public Library | 123909 | zip+fuzzy 0.75 | user 2026-12-11 |
| Community Free Library | Community Free Library | 124910 | city | user 2026-12-11 |
| Community Library Of Dewitt & Jamesville | Dewitt Community Library | 124487 | manual | user 2026-12-11 |
| Concord Public Library | The Hulbert Library Of The Town Of Concord | 124839 | zip+fuzzy 0.64 | user 2026-12-11 |
| Cornelius Vanderbilt Whitney Long Lake Library | Long Lake Library | 159858 | city | user 2026-12-11 |
| Deruyter Free Library | De Ruyter Free Library | 124412 | zip+fuzzy 0.94 | user 2026-12-11 |
| Didymus Thomas Library | Didymus Thomas Mem Library | 124572 | zip+fuzzy 0.88 | user 2026-12-11 |
| Dr. Sandor & Berthe Benedek Memorial Library | Benedek Memorial Library | 125116 | manual | user 2026-12-11 |
| Earlville Free Library | Earlville Free Library | 124517 | zip_any_county 1.00 | user 2026-12-11 |
| Edith B. Ford Memorial Library Of Ovid, New York | Edith B Ford Memorial Library | 124940 | zip+fuzzy 0.80 | user 2026-12-11 |
| Ellenburg Sarah A. Munsil Free Library | Sarah A. Munsil Free Library | 158065 | zip+fuzzy 0.74 | user 2026-12-11 |
| Ellington Farman Library | Farman Free Library | 125025 | manual | user 2026-12-11 |
| Ethelbert B. Crawford Public Library | Ethelbert B Crawford Puplic  Library | 124262 | zip+fuzzy 0.84 | user 2026-12-11 |
| Free Library Of The Belmont Literary And Historical Society | Belmont Literary And Historical Society Free Library | 125080 | zip_any_county 1.00 | user 2026-12-11 |
| Galway Public Library | Galway Public Libray | 224928 | city | user 2026-12-11 |
| George F. Johnson Memorial Library | George F Johnson Mem Library | 124703 | zip+fuzzy 0.89 | user 2026-12-11 |
| George P. & Susan Platt Cady Library | George & Susan Platt Cady Lib | 124726 | zip+fuzzy 0.96 | user 2026-12-11 |
| Gorham Free Library | Gorham Free Library | 124904 | zip_any_county 1.00 | user 2026-12-11 |
| Goshen Public Library And Historical Society | Goshen Public Library | 123729 | city | user 2026-12-11 |
| Greater Poughkeepsie Library District | Poughkeepsie Public Library District | 17031383 | zip+fuzzy 0.75 | user 2026-12-11 |
| Guernsey Memorial Library Of Norwich | Guernsey Memorial Library | 124729 | zip+fuzzy 0.67 | user 2026-12-11 |
| Haverstraw Kings Daughters Public Library | King'S Daughters Pub Library | 123733 | zip+fuzzy 0.65 | user 2026-12-11 |
| Hepburn Library | Colton-Hepburn Library | 124634 | zip+fuzzy 0.67 | user 2026-12-11 |
| Hillside Public Library Of New Hyde Park | New Hyde Park Public Library | 123784 | zip+fuzzy 0.67 | user 2026-12-11 |
| Hoag Library Of The Swan Library Association | Swan Library | 124871 | zip+fuzzy 0.62 | user 2026-12-11 |
| Hollwedel Memorial Library | PAVILION PUBLIC LIBRARY | 150189 | manual | user 2026-12-11 |
| Irvington Pub Lib Guiteau Foundation | Irvington Public Library | 123648 | manual | user 2026-12-11 |
| Irvington Pub Lib Guiteau Foundation | Village Of Irvington Library | 16080253 | manual | user 2026-12-11 |
| Jordan Bramley Library | Jordan Jl Bramley Free Library | 124431 | zip+fuzzy 0.90 | user 2026-12-11 |
| Julia L. Butterfield Memorial Library | Julia L Butterfield Mem Lib | 123632 | zip+fuzzy 0.90 | user 2026-12-11 |
| Kirby Free Library Of Salisbury | Kirby Free Library | 147277 | manual | user 2026-12-11 |
| Livingston Manor-Roscoe Library | Roscoe Free Library | 124281 | city | user 2026-12-11 |
| Livingston Manor-Roscoe Library | Livingston Manor Free Library System | 17050838 | manual | user 2026-12-11 (RCLS letterhead: Livingston Manor and Roscoe branches) |
| Livingston Manor-Roscoe Library | Livingston Manor Free Library | 124277 | manual | user 2026-12-11 (RCLS letterhead: Livingston Manor and Roscoe branches) |
| Louise Adelia Read Memorial Library | Louise A Read Memorial Library | 124712 | zip+fuzzy 0.84 | user 2026-12-11 |
| Margaret Reaney Memorial Library | Margaret Reaney Mem Library | 124579 | zip_any_county 0.88 | user 2026-12-11 |
| Mary E. Seymour Memorial Free Library | Mary E Seymour Mem Free Lib | 125064 | zip+fuzzy 0.89 | user 2026-12-11 |
| Mastics-Moriches-Shirley Community Lib | Mastic-Moriches-Shirley Community Library | 17031515 | zip+fuzzy 0.98 | user 2026-12-11 |
| Morton Memorial Library And Community House | Morton Memorial Library | 124247 | zip+fuzzy 0.67 | user 2026-12-11 |
| New City Free Library | New City Free Library | 123745 | city | user 2026-12-11 |
| New York Public Library | New York Public Library | 123602 | manual | user 2026-12-11 |
| Nineveh Pub Lib Of Colesville Township | Nineveh Pub Lib-Colesville Twp | 124727 | zip+fuzzy 0.90 | user 2026-12-11 |
| North East- Millerton Library | Northeast Millerton Library | 124223 | zip+fuzzy 0.97 | user 2026-12-11 |
| Northville Public Library | Northville Public Library | 124097 | zip_any_county 1.00 | user 2026-12-11 |
| Ogden Farmers` Library | Ogden Farmer'S Library | 124967 | zip+fuzzy 0.84 | user 2026-12-11 |
| Osceola Public Library | Osceola Public Library | 199423 | zip_any_county 1.00 | user 2026-12-11 |
| Prattsburg Free Library | Prattsburgh Free Library | 149439 | zip+fuzzy 0.95 | user 2026-12-11 |
| Reading Room Association Of Gouverneur | Gouverneur Reading Rm Library | 124644 | zip+fuzzy 0.87 | user 2026-12-11 |
| Richburg Colonial Library | Colonial Library | 125054 | zip+fuzzy 0.64 | user 2026-12-11 |
| Richfield Springs Public Library | Richfield Spgs Public Library | 124574 | zip+fuzzy 0.90 | user 2026-12-11 |
| Rouses Point Dodge Memorial Library | Dodge Memorial Library | 124374 | manual | user 2026-12-11 |
| Royalton Hartland Community Library | Middleport Free Library | 124821 | city | user 2026-12-11 |
| Ruth Keeler Memorial Library | North Salem Free Library | 123666 | city | user 2026-12-11 |
| Sarah Hull Hallock Free Library | Sarah H Hallock Free Library | 124224 | zip+fuzzy 0.91 | user 2026-12-11 |
| Seneca Nation Library | Seneca Nation Library-Allegany Branch | 16078683 | zip+fuzzy 0.74 | user 2026-12-11 |
| Seymour Library | Seymour Library-Brockport | 124877 | city | user 2026-12-11 |
| Seymour Public Library District | Seymour Library-Auburn | 124388 | zip+fuzzy 0.67 | user 2026-12-11 |
| Smithtown Special Library District | Smithtown Library | 123972 | zip+fuzzy 0.69 | user 2026-12-11 |
| Starr Institute | Starr Library | 124245 | manual | user 2026-12-11 |
| Tappan-Spaulding Memorial Library | Tappan-Spaulding Mem Library | 124724 | zip+fuzzy 0.89 | user 2026-12-11 |
| The Community Library | The Community Library | 124056 | city | user 2026-12-11 |
| The Field Library | Field Library Of Peekskill | 123670 | city | user 2026-12-11 |
| The Hampton Library In Bridgehampton | Hampton Library | 123994 | city | user 2026-12-11 |
| Ticonderoga Black Watch Memorial Library | Black Watch Memorial Library | 124331 | zip+fuzzy 0.65 | user 2026-12-11 |
| Town Of Collins Public Library | Town Of Collins Public Library | 124778 | zip_any_county 1.00 | user 2026-12-11 |
| Tupper Lake Public Library | Goff-Nelson Memorial Library | 124379 | manual | user 2026-12-11 |
| Village Of Fair Haven Public Library | Fair Haven Public Library | 124420 | zip_any_county 1.00 | user 2026-12-11 |
| Waterloo Library And Historical Society | Waterloo Lib & Historical Soc | 124475 | zip+fuzzy 0.90 | user 2026-12-11 |
| Watkins Glen Cen Sch Dis Free Pub Lib | Watkins Glen Sch Dist Free Lib | 125124 | zip+fuzzy 0.75 | user 2026-12-11 |
| Wells Memorial Library | Wells Memorial Library | 124381 | zip_any_county 1.00 | user 2026-12-11 |
| Westbury Memorial Public Library | Westbury Mem Public Library | 123874 | zip+fuzzy 0.80 | user 2026-12-11 |
| Wilmington E.M. Cooper Memorial P L | Wilmington E.M. Cooper Memorial Public Library | 158066 | zip+fuzzy 0.92 | user 2026-12-11 |
