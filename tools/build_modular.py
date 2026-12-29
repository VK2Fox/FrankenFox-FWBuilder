#!/usr/bin/env python3
"""Engineering-only build using the released v1.9 source, with selected native switches."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schema.json").read_text())

def resolve(mask):
    options = SCHEMA["options"]
    if not re.fullmatch("[01]{" + str(len(options)) + "}", mask):
        raise ValueError("Invalid feature configuration")
    selected = {o["id"] for o, enabled in zip(options, mask) if enabled == "1"}
    for o in options:
        if o["id"] in selected and not set(o.get("requires", [])).issubset(selected):
            raise ValueError("Missing dependency for " + o["id"])
    flags = {f: bit == "1" for o, bit in zip(options, mask) for f in o["flags"]}
    flags.update({f: False for f in ("NET_HTTP","SFR","SATELLITE_TLE","CW","AIR_RAW")})
    flags.update(FM=True, DMR=True)
    return selected, {k: "y" if v else "n" for k, v in flags.items()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=pathlib.Path, required=True)
    parser.add_argument("--mask", required=True)
    parser.add_argument("--out", type=pathlib.Path, required=True)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    selected, flags = resolve(args.mask)
    if args.validate_only:
        print(json.dumps(flags, sort_keys=True)); return
    source = args.source.resolve()
    out = args.out.resolve()
    if subprocess.check_output(["git","rev-parse","HEAD"], cwd=source, text=True).strip() != SCHEMA["source"]:
        raise RuntimeError("Unexpected firmware source")
    # Execute the exact released preparation + host regressions, stopping immediately
    # before its hard-coded full-profile flags. No change to existing release scripts.
    original = (source / "tools/build_v19_engineering.py").read_text()
    marker = '\nflags=["CONFIG_"+x+"=y"'
    if original.count(marker) != 1:
        raise RuntimeError("Released preparation marker changed")
    prep = source / "tools/prepare_modular_engineering.py"
    prep.write_text(original.split(marker,1)[0] + "\n")
    try:
        subprocess.run([sys.executable,str(prep)],cwd=source,check=True)
    finally:
        prep.unlink(missing_ok=True)
    tree = source / "build/v19-engineering-source"
    tool = tree / "tools/docker/csky-toolchain/run.sh"
    cmd = [str(tool),"make","BOARD=dm32",*[f"CONFIG_{k}={v}" for k,v in flags.items()]]
    proc = subprocess.Popen([*cmd,"-j2","all","stack-check"],cwd=tree,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    lines = []
    for line in proc.stdout:
        print(line,end="",flush=True); lines.append(line)
    if proc.wait(): raise RuntimeError("Native build or stack check failed")
    log = "".join(lines)
    # GNU ld's --print-memory-usage reports both byte counts and limits.
    def bytes_for(amount, unit):
        return round(float(amount) * {"B":1,"KB":1024,"MB":1048576}[unit])
    ram = re.findall(r"(?m)^\s*RAM:\s+(\d+(?:\.\d+)?)\s*(B|KB|MB)\s+(\d+(?:\.\d+)?)\s*(B|KB|MB)",log)
    if not ram: raise RuntimeError("Missing linker RAM report")
    used_ram = bytes_for(*ram[-1][:2])
    if used_ram > SCHEMA["ram"]: raise RuntimeError("RAM limit exceeded")
    config = subprocess.check_output([*cmd,"-s","print-config"],cwd=tree,text=True)
    features = dict(re.findall(r"(?m)^([A-Z][A-Z0-9_]+)=(y|n)$",config))
    for k,v in flags.items():
        if features.get(k) != v: raise RuntimeError(f"Resolved switch mismatch: {k}")
    for required in ("CPS_OPENFW","CPS_FAST","HOSTLINK","SCAN","DUAL_WATCH","WATCHDOG"):
        if features.get(required) != "y": raise RuntimeError("Missing mandatory feature: "+required)
    data = (tree / "build/dm32/rfoundry_dm32.bin").read_bytes()
    if not 0 < len(data) <= SCHEMA["flash"]: raise RuntimeError("Application flash limit exceeded")
    out.mkdir(parents=True,exist_ok=True)
    (out/"firmware.bin").write_bytes(data)
    (out/"resolved-features.json").write_text(json.dumps(features,indent=2))
    manifest = {
        "format":"frankenfox-modular-v1","board":"dm32","source_commit":SCHEMA["source"],
        "mask":args.mask,"selected":sorted(selected),"features":features,
        "sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data),"ram_bytes":used_ram,
        "flash_limit":SCHEMA["flash"],"ram_limit":SCHEMA["ram"],
        "codec_included":False,"hardware_tested":False,"stack_checked":True,
        "run_id":os.environ.get("GITHUB_RUN_ID",""),"recipe_commit":os.environ.get("GITHUB_SHA",""),
        "version":"v2.0-eng-"+args.mask,
        "corresponding_source":"https://github.com/VK2Fox/FrankenFox/releases/tag/v1.9",
        "codeplug":"FF12/2"
    }
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    shutil.copy2(tree/"LICENSE",out/"RADIOFOUNDRY-LICENSE.txt")
    shutil.copy2(source/"upstream/dm32-nxdn-p25/LICENSE",out/"DONOR-GPL-3.0.txt")
    print("Verified native profile:",json.dumps(manifest))
    # Rebuild the actual same-config simulator. Never copy the full v1.9 simulator.
    sim_script=source/"tools/build_modular_sim_engineering.py"
    sim_code=(source/"tools/build_multimode_sim.py").read_text()
    # Propagate the optional receive-mode switches omitted by the original full-profile simulator.
    old='"SIG_TONES","DSTAR_TX_EQ")'
    if sim_code.count(old)!=1: raise RuntimeError("Simulator switch marker changed")
    sim_script.write_text(sim_code.replace(old,'"SIG_TONES","DSTAR_TX_EQ","AM_RX","BCAST_FM","APRS_AFSK","APRS_DMR","APRS_RX","APRS_IGATE","GPS_SKY","GPS_UTM")'))
    try:
        subprocess.run([sys.executable,str(sim_script),str(tree),
                        str(out/"simulator"),str(out/"resolved-features.json"),SCHEMA["source"]],cwd=source,check=True)
    finally:
        sim_script.unlink(missing_ok=True)
    sim_info=out/"simulator/release.json"
    info=json.loads(sim_info.read_text())
    if info["features"]!=features or info["source_commit"]!=SCHEMA["source"]:
        raise RuntimeError("Simulator configuration mismatch")
    info["version"]=manifest["version"]
    sim_info.write_text(json.dumps(info,indent=2))
    manifest["simulator_sha256"]={n:hashlib.sha256((out/"simulator"/n).read_bytes()).hexdigest() for n in ("radio-ui.mjs","radio-ui.wasm")}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("Native profile and matching simulator built successfully")

if __name__ == "__main__":
    main()
