#!/usr/bin/env python3
"""Engineering-only build using the radio-tested v1.9.1 source, with selected native switches."""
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
SCHEMA = json.loads((ROOT / "schema-v191.json").read_text())
ROTARY = {"protocol":1,"default":"channel","modes":["channel","auto","talkgroup"],"codeplug_group_fallback":True,"host_regression":True}
from ff_display_theme import decode, apply_theme

def resolve(mask):
    options = SCHEMA["options"]
    if not re.fullmatch(r"(?:[01]{14}|[01]{16})", mask):
        raise ValueError("Invalid feature configuration")
    mask = mask.ljust(len(options),"0")
    selected = {o["id"] for o, enabled in zip(options, mask) if enabled == "1"}
    for o in options:
        if o["id"] in selected and not set(o.get("requires", [])).issubset(selected):
            raise ValueError("Missing dependency for " + o["id"])
    flags = {f: bit == "1" for o, bit in zip(options, mask) for f in o["flags"]}
    flags.update({f: False for f in ("NET_HTTP","SFR","CW","AIR_RAW")})
    flags.update(FM=True, DMR=True)
    if "satellite" in selected:
        flags["DEBUGLINK"] = True
    return selected, {k: "y" if v else "n" for k, v in flags.items()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=pathlib.Path, required=True)
    parser.add_argument("--mask", required=True)
    parser.add_argument("--out", type=pathlib.Path, required=True)
    parser.add_argument("--display", default="")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    selected, flags = resolve(args.mask)
    if args.display:
        if len(args.mask)!=16: raise ValueError("Display theme needs a 16-bit mask")
        decode(args.display)
    if args.validate_only:
        print(json.dumps(flags, sort_keys=True)); return
    source = args.source.resolve()
    out = args.out.resolve()
    if subprocess.check_output(["git","rev-parse","HEAD"], cwd=source, text=True).strip() != SCHEMA["source"]:
        raise RuntimeError("Unexpected firmware source")
    # Execute the exact released preparation + host regressions, stopping immediately
    # before its hard-coded full-profile flags. No change to existing release scripts.
    original = (source / "tools/build_v19_engineering.py").read_text()
    marker = '\nflags=["RFOUNDRY_RELEASE=v1.9.1"]'
    if original.count(marker) != 1:
        raise RuntimeError("Released preparation marker changed")
    prep = source / "tools/prepare_modular_engineering.py"
    prefix=original.split(marker,1)[0]
    if prefix.count('ROOT/"tests/test_v191.py",tree')!=1 or prefix.count('ROOT/"firmware/signals/v191.patch"')!=1:
        raise RuntimeError("v1.9.1 source and regression must be applied")
    prep.write_text(prefix + "\n")
    try:
        subprocess.run([sys.executable,str(prep)],cwd=source,check=True)
    finally:
        prep.unlink(missing_ok=True)
    tree = source / "build/v19-engineering-source"
    # Fail closed if the verified v1.9.1 radio lookup or encoder path is absent.
    for path,markers in {
        "core/codeplug/codeplug.c":("bool codeplug_tg_read(", "tg_range(", "TG_LAST"),
        "core/ui/ui_menus.c":("bool ui_ff_encoder_step(", "codeplug_tg_read(mode,last_slot,raw)", "Rotary encoder", "Groups on page"),
        "core/ui/ui_app.c":("ui_ff_encoder_step(", "void ui_quick_open_tg("),
    }.items():
        prepared=(tree/path).read_text()
        if any(m not in prepared for m in markers): raise RuntimeError("Missing v1.9.1 rotary path in "+path)
    print("v1.9.1 rotary codeplug fallback and host regressions required",flush=True)
    # Gate the existing donor nearby-channel UI independently of APRS.
    # Exact markers ensure upstream edits cannot silently drop this option.
    def replace_once(path, old, new, count=1):
        p = tree / path
        text = p.read_text()
        if text.count(old) != count:
            raise RuntimeError(f"Unexpected marker in {path}: {old}")
        p.write_text(text.replace(old, new))
    replace_once("config/features.mk", "CONFIG_SATELLITE_TLE ?= n", "CONFIG_SATELLITE_TLE ?= n\nCONFIG_FF_NEARBY ?= n")
    replace_once("config/features.mk", "FEATURES += SATELLITE_TLE", "FEATURES += SATELLITE_TLE FF_NEARBY")
    replace_once("core/config.h", "#ifndef CONFIG_SATELLITE_TLE", "#ifndef CONFIG_FF_NEARBY\n#define CONFIG_FF_NEARBY 0\n#endif\n#if CONFIG_FF_NEARBY && (!CONFIG_GPS || !CONFIG_APRS_RX)\n#error FF_NEARBY requires GPS and APRS RX\n#endif\n#ifndef CONFIG_SATELLITE_TLE")
    replace_once("core/ui/ui_menus.c", "#if CONFIG_GPS && CONFIG_APRS_RX", "#if CONFIG_GPS && CONFIG_APRS_RX && CONFIG_FF_NEARBY", 3)
    replace_once("core/hostlink/build_info.c", '#if CONFIG_SATELLITE_TLE\n\t"SATELLITE_TLE,"', '#if CONFIG_FF_NEARBY\n\t"FF_NEARBY,"\n#endif\n#if CONFIG_SATELLITE_TLE\n\t"SATELLITE_TLE,"')
    # Synthetic POCSAG bit-stream decoding is a host-only test, not RF support.
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(source/"tests/test_pocsag.c"), str(source/"firmware/signals/pocsag.c"), "-o", str(tree/"build/ffPocsagTest")], check=True)
    subprocess.run([str(tree/"build/ffPocsagTest")], check=True)
    if "satellite" in selected:
        subprocess.run(["make", "-C", str(tree/"tests/host"), "-j2", "run-satellite"], check=True)
        subprocess.run([sys.executable, "satelliteTleTest.py"], cwd=tree/"tests/host", check=True)
    if args.display: apply_theme(tree,args.display)
    tool = tree / "tools/docker/csky-toolchain/run.sh"
    cmd = [str(tool),"make","BOARD=dm32","RFOUNDRY_RELEASE=v2.3-eng",*[f"CONFIG_{k}={v}" for k,v in flags.items()]]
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
        "format":"frankenfox-display-v2" if args.display else "frankenfox-modular-v3","board":"dm32","source_commit":SCHEMA["source"],
        "rotary_encoder":ROTARY,
        "mask":args.mask,"selected":sorted(selected),"features":features,
        "sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data),"ram_bytes":used_ram,
        "flash_limit":SCHEMA["flash"],"ram_limit":SCHEMA["ram"],
        "codec_included":False,"hardware_tested":False,"stack_checked":True,
        "run_id":os.environ.get("GITHUB_RUN_ID",""),"recipe_commit":os.environ.get("GITHUB_SHA",""),
        "version":("v2.3-display-"+args.mask+"-"+args.display) if args.display else "v2.3-eng-"+args.mask,
        "corresponding_source":"https://github.com/VK2Fox/FrankenFox/releases/tag/v1.9.1",
        "codeplug":"FF12/2"
    }
    if args.display:
        manifest["display_code"]=args.display
        (out/"display-theme.json").write_text(json.dumps({"code":args.display,"theme":decode(args.display),"layout_compiled":False},indent=2)+"\n")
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
    sim_script.write_text(sim_code.replace(old,'"SIG_TONES","DSTAR_TX_EQ","AM_RX","BCAST_FM","APRS_AFSK","APRS_DMR","APRS_RX","APRS_IGATE","GPS_SKY","GPS_UTM","FF_NEARBY")'))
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
    info["rotary_encoder"]=ROTARY
    if args.display: info["display_code"]=args.display
    sim_info.write_text(json.dumps(info,indent=2))
    manifest["simulator_sha256"]={n:hashlib.sha256((out/"simulator"/n).read_bytes()).hexdigest() for n in ("radio-ui.mjs","radio-ui.wasm")}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("Native profile and matching simulator built successfully")

if __name__ == "__main__":
    main()
