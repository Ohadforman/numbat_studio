# Station error codes

Every message from the installer (`I…`), the self-test (`S…`/`E…`/`W…`) and the dataset runner
(`F…`, per design) carries a code. When something goes wrong, paste the **STATION REPORT** block
(or the runner's `finished:` lines) into the chat; the codes say where to look.

Status words: `OK` passed · `WARN` works but not optimal · `FAIL` must be fixed · `SKIP` not run.

## Installer (`install_station.bat`)

| Code | Meaning | Usual fix |
|---|---|---|
| I100 | Bundle folder or MANIFEST.txt not found | Run from the copied `numbat_studio\station` folder; copy `offline_bundle` next to `numbat_studio` |
| I101 | A file listed in MANIFEST.txt is missing | Re-copy the bundle from the disc |
| I102 | File checksum mismatch (corrupted copy) | Re-copy that file |
| I110 | VC++ runtime install failed | Run `offline_bundle\vc_redist.x64.exe` by hand |
| I120 | Python install failed | Run the Python installer by hand into `C:\SBS\py3XX` |
| I130 | Gmsh unzip failed | Unzip `gmsh-*-Windows64.zip` to `C:\SBS\gmsh` |
| I140 | NumBAT backend not found after its installer | Install NumBAT to `C:\SBS\NumBAT` (default options) and re-run |
| I150 | Creating the simulation venv failed | See install log |
| I151 | Offline package install failed (sim venv) | A wheel is missing for this Python version: tell me the package name |
| I160 | Offline package install failed (GPU/train venv) | Same, for PyTorch |

## Self-test (`run_selftest.bat`)

| Code | Check | FAIL/WARN meaning | Usual fix |
|---|---|---|---|
| E101 | Python version | Older than 3.10 | Use the bundled Python |
| E102 | Packages | A required package does not import | Re-run installer; send the package name |
| E103 | App code | NumBAT Studio modules do not import | Send the traceback in the JSON report |
| W104 | RAM | Less than 16 GB available | Close programs / reduce workers |
| W105 | Disk | Less than 50 GB free on the data drive | Free space or pick another `--data-dir` |
| E106 | Unit tests | pytest suite failed | Send the report |
| E201 | Gmsh | gmsh.exe not found | Check `NUMBAT_PATH_GMSH` in `C:\SBS\sbs_env.bat` |
| E202 | Gmsh | gmsh.exe does not run | Missing VC++ runtime (I110) |
| E210 | NumBAT | `import numbat` failed | Check `NUMBAT_BACKEND_DIR` |
| E211 | NumBAT | Compiled core (nb_fortran) did not load | Run `station\diagnose_numbat.bat` and paste the NUMBAT DIAGNOSIS block: it lists the DLLs nb_fortran needs and which one is missing, plus the exact Python error |
| E212 | NumBAT import failed on GitPython (`import git`) | re-run install_station.bat (installs gitpython/gitdb/smmap offline); check sbs_env.bat has GIT_PYTHON_REFRESH=quiet |
| W212 | NumBAT | Version differs from the one validated on the Mac | Usually fine if E230/E231 pass |
| E220 | Physics | Glass model or 1-D estimator failed | Send the report |
| E230 | Reference solve | A reference design failed (an F-code is attached) | See F-code |
| E231 | Reference solve | Results differ from the Mac reference beyond tolerance | Send the report (numbers inside) |
| W232 | Reference solve | Slower than expected | Power plan "Best performance", check thermal throttling |
| E301 | Parallel | Designs fail only when many run at once | Usually memory: reduce workers |
| W302 | Parallel | RAM would not fit the fastest worker count | Recommendation already reduced; consider more RAM for WSL/Windows |
| E401 | GPU | PyTorch not installed in the train venv | Re-run installer (I160) |
| E402 | GPU | CUDA not available | Install/update the NVIDIA driver (offline driver package) |
| E403 | GPU | PyTorch build lacks this GPU's architecture (RTX 50xx = sm_120) | Needs the CUDA 12.8 PyTorch wheels in the bundle |
| E404 | GPU | GPU math gives wrong results | Driver problem; update driver |
| E405 | GPU | Training benchmark failed | Send the report |
| W406 | GPU | Less than 8 GB free GPU memory | Close GPU programs |
| W501 | CPU+GPU | GPU training slows CPU solves by >20 % | Leave 1-2 cores free for the GPU feeder |
| E502 | CPU+GPU | Combined run failed | Send the report |
| W601 | Disk | Write speed below 100 MB/s | Use an SSD for `--data-dir` |
| E602 | Disk | Data directory not writable | Pick another folder |

## Dataset runner (per design, in `records.jsonl` → `error_code`)

| Code | Meaning |
|---|---|
| F100 | Timeout (`--timeout`) |
| F110 | NumBAT not importable in the worker |
| F120 | NumBAT aborted: mesh / Gmsh |
| F121 | NumBAT aborted: invalid structure |
| F122 | NumBAT aborted: eigen-solver failure |
| F129 | NumBAT aborted: other |
| F130 | Python exception in the workflow |
| F150 | Solver process crashed (segfault / out of memory) |
| F190 | Runner internal error |

A few F120-F129 per thousand random designs is normal (extreme random geometries); a high rate
of one code is what to report.

## Download codes (fetch_offline_bundle.bat, on the internet computer)

| Code | Meaning | Fix |
|---|---|---|
| D101 | a release file failed to download | run fetch_offline_bundle.bat again (it resumes) |
| D102 | a downloaded file has the wrong checksum | delete `offline_bundle` and `offline_bundle_parts`, run again |

## Feedback codes (make_feedback.bat)

| Code | Meaning | What happens next |
|---|---|---|
| D200 | no dataset records found | run run_dataset.bat first (or pass --data-dir) |
| D201 | no self-test report | run run_selftest.bat |
| D210 | more than 5 % of designs failed or timed out | send the feedback zip: failures_*.jsonl has the log tails |
| D211 | one run folder mixes records from different calibrations | start a new run folder (new seed) after every code update |
| D212 | fewer than 80 % of finished designs guide light | sampler/design-space issue, fixed on the development side |
| D213 | more than 30 % of designs needed 3x mesh coarsening | compare with the convergence report; solver policy may change |
| D214 | suspicious finished designs (no FWHM, gain <= 0, BFS out of range, band not covered) | outliers_*.jsonl goes back for inspection |
| D215 | fewer than 40 % of finished designs have high spectral confidence | expected for very random multi-ring designs; training down-weights them |
| D216 | the 5 % strict-settings audit shows median error > 3 % (FWHM/gain) or > 1 MHz (BFS) on high-confidence designs | development raises the dataset solver settings |
| V300 | validation not run on the station | optional: run_station_validation.bat 8 once per code version |
| V301 | station validation differs from the Mac by > 0.1 % | different NumBAT/BLAS build: report it, numbers will be compared |
| V302 | a check passes on one machine and fails on the other | report it |
