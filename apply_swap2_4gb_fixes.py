import re
import sys
from pathlib import Path

ROOT = Path(".")

DEADLY_SHADERS = [
    "d15370a382630d4e",
    "9442573ee4ace011",
    "e6be82d835fbe4d3",
    "ba079f68ae288dba",
]

FORCED_ENVS = {
    "DM_MEM_FILEBACK": "1",
    "DM_MEM_FILEBACK_KINDS": "shader,texture",
    "DM_VK_GIVE_BACK": "1",
    "DM_VK_GPL": "0",
    "DM_VK_PSO_ASYNC": "0",
    "DM_VK_DLSS": "0",
    "DM_VK_FSR": "0",
    "DM_VK_NDSR": "bilinear",
    "DM_VK_HANG_EXIT": "0",
    "DM_VK_DISPATCH_OFF": ",".join(DEADLY_SHADERS),
}


def iter_c_files(subpath: str = ""):
    base = ROOT / subpath if subpath else ROOT
    if not base.exists():
        base = ROOT
    for p in base.rglob("*"):
        if any(part in ("third_party", ".git", "build", ".gradle") for part in p.parts):
            continue
        if p.suffix in (".c", ".cc", ".cpp", ".h") and p.is_file():
            yield p


def insert_after_top_headers(src: str, helper_code: str) -> str:
    """Insere código auxiliar após o bloco inicial de #include sem quebrar #define _GNU_SOURCE nem #ifdef."""
    lines = src.splitlines(keepends=True)
    last_top_inc = -1
    ifdef_depth = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#if"):
            ifdef_depth += 1
        elif stripped.startswith("#endif") and ifdef_depth > 0:
            ifdef_depth -= 1
        elif stripped.startswith("#include") and ifdef_depth == 0:
            last_top_inc = idx
        elif last_top_inc != -1 and stripped and not stripped.startswith(("#", "//", "/*")):
            break

    if last_top_inc != -1:
        lines.insert(last_top_inc + 1, "\n" + helper_code + "\n")
        return "".join(lines)
    return helper_code + "\n" + src


def find_enclosing_block_end(src: str, pos: int) -> int:
    depth = 0
    open_idx = -1
    for i in range(pos, -1, -1):
        ch = src[i]
        if ch == "}":
            depth += 1
        elif ch == "{":
            if depth == 0:
                open_idx = i
                break
            depth -= 1
    if open_idx == -1:
        return -1

    depth = 0
    for j in range(open_idx, len(src)):
        ch = src[j]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return j
    return -1


def patch_nxlaunch_envs():
    targets = [p for p in iter_c_files() if p.name == "nxlaunch.c"]
    if not targets:
        print("[ERROR] nxlaunch.c não encontrado!", file=sys.stderr)
        sys.exit(1)

    for target in targets:
        src = target.read_text(encoding="utf-8", errors="ignore")
        marker = "/* SWAP2_4GB_FORCED_ENVS */"
        if marker in src:
            print(f"[OK] {target} já patcheado.")
            continue

        env_lines = [f"    {marker}"]
        for k, v in FORCED_ENVS.items():
            env_lines.append(f'    setenv("{k}", "{v}", 1);')
        env_block = "\n" + "\n".join(env_lines) + "\n"

        # Estratégia 1: Qualquer loop que contenha setenv ou putenv (independente do nome da variável)
        m_env_call = re.search(r"\b(?:setenv|putenv)\s*\([^;]+\)\s*;", src)
        if m_env_call:
            loop_end = find_enclosing_block_end(src, m_env_call.start())
            if loop_end != -1:
                src = src[: loop_end + 1] + env_block + src[loop_end + 1 :]
                target.write_text(src, encoding="utf-8")
                print(f"[PATCH] Envs blindadas após bloco setenv/putenv em {target}")
                continue

        # Estratégia 2: Função JNI (JNIEXPORT ... Java_...)
        m_jni = re.search(r"JNIEXPORT\s+\w+\s+JNICALL\s+Java_[^{]+\{", src)
        if m_jni:
            fn_end = find_enclosing_block_end(src, m_jni.end() - 1)
            if fn_end != -1:
                last_ret = src.rfind("return", m_jni.end(), fn_end)
                insert_pos = src.rfind("\n", m_jni.end(), last_ret) if last_ret != -1 else fn_end
                src = src[:insert_pos] + env_block + src[insert_pos:]
                target.write_text(src, encoding="utf-8")
                print(f"[PATCH] Envs blindadas no escopo JNI em {target}")
                continue

        # Estratégia 3: Construtor C executado automaticamente ao carregar a lib (.so)
        ctor_block = (
            f"\n{marker}\n"
            f"__attribute__((constructor(101))) static void swap2_force_4gb_envs(void) {{\n"
            + "\n".join(f'    setenv("{k}", "{v}", 1);' for k, v in FORCED_ENVS.items())
            + "\n}\n"
        )
        src = insert_after_top_headers(src, ctor_block)
        target.write_text(src, encoding="utf-8")
        print(f"[PATCH] Envs blindadas via constructor em {target}")


def patch_vk_panvk_and_shaders():
    marker = "/* SWAP2_4GB_VK_GUARD */"
    helper_c = f"""
{marker}
#ifndef SWAP2_4GB_VK_GUARD_H
#define SWAP2_4GB_VK_GUARD_H
#include <stdint.h>
#include <string.h>

static inline int swap2_is_deadly_hash_u64(uint64_t h) {{
    return h == 0xd15370a382630d4eULL ||
           h == 0x9442573ee4ace011ULL ||
           h == 0xe6be82d835fbe4d3ULL ||
           h == 0xba079f68ae288dbaULL;
}}

static inline int swap2_is_deadly_hash_str(const char *s) {{
    if (!s) return 0;
    return strstr(s, "d15370a382630d4e") != NULL ||
           strstr(s, "9442573ee4ace011") != NULL ||
           strstr(s, "e6be82d835fbe4d3") != NULL ||
           strstr(s, "ba079f68ae288dba") != NULL;
}}
#endif
"""

    vk_patched = 0
    for p in iter_c_files("dm/gfx"):
        src = p.read_text(encoding="utf-8", errors="ignore")
        if marker in src:
            vk_patched += 1
            continue

        orig = src

        # 1. Força hang_exit e event_wait = 0 em atribuições
        src = re.sub(r"(\bhang_exit\s*=\s*)(?:\(bool\)\s*)?(?:1U?|true|TRUE)\b", r"\g<1>0", src)
        src = re.sub(r"(\bevent_wait\s*=\s*)(?:\(bool\)\s*)?(?:1U?|true|TRUE)\b", r"\g<1>0", src)

        # 2. Injeta helpers protegidos por #ifndef nos arquivos que tratam DM_VK_DISPATCH_OFF / .deadly
        if "DM_VK_DISPATCH_OFF" in src or ".deadly" in src:
            src = insert_after_top_headers(src, helper_c)
            src = re.sub(
                r"(\b(?:compile|create|build)_\w*(?:shader|pso|pipeline)\w*\s*\([^)]*const\s+char\s*\*\s*(\w+)[^)]*\)\s*\{)",
                r"\1\n    if (swap2_is_deadly_hash_str(\2)) return 0;",
                src,
            )

        if src != orig:
            p.write_text(src, encoding="utf-8")
            vk_patched += 1
            print(f"[PATCH] dm/gfx ajustado em {p}")

    print(f"[INFO] Arquivos modificados em dm/gfx: {vk_patched}")


def replace_dav1d_calls(src: str, marker: str):
    out = []
    idx = 0
    count = 0
    pattern = re.compile(r"\bdav1d_default_settings\s*\(")

    while True:
        m = pattern.search(src, idx)
        if not m:
            out.append(src[idx:])
            break

        out.append(src[idx : m.start()])
        paren_start = m.end() - 1
        depth = 0
        end_paren = -1
        for i in range(paren_start, len(src)):
            if src[i] == "(":
                depth += 1
            elif src[i] == ")":
                depth -= 1
                if depth == 0:
                    end_paren = i
                    break

        if end_paren == -1:
            out.append(src[m.start() :])
            break

        semi = src.find(";", end_paren)
        if semi == -1:
            out.append(src[m.start() :])
            break

        arg = src[paren_start + 1 : end_paren].strip()
        full_call = src[m.start() : semi + 1]
        acc = f"({arg[1:].strip()})." if arg.startswith("&") else f"({arg})->"

        replacement = (
            f"do {{ {marker} {full_call} "
            f"{acc}n_threads = 1; "
            f"{acc}max_frame_delay = 1; }} while (0);"
        )
        out.append(replacement)
        idx = semi + 1
        count += 1

    return "".join(out), count


def patch_dav1d_and_nup():
    marker_dav1d = "/* SWAP2_4GB_DAV1D */"
    marker_nup = "/* SWAP2_4GB_NUP_16MB */"
    dav1d_count = 0
    nup_count = 0

    for p in iter_c_files():
        src = p.read_text(encoding="utf-8", errors="ignore")
        orig = src

        if "dav1d_default_settings" in src and marker_dav1d not in src:
            src, c = replace_dav1d_calls(src, marker_dav1d)
            dav1d_count += c

        if ("nup" in p.name.lower() or ".nup" in src) and marker_nup not in src:
            src, c1 = re.subn(
                r"\b(?:32|64|128|256|512)\s*<<\s*20\b",
                f"(16 << 20) {marker_nup}",
                src,
            )
            src, c2 = re.subn(
                r"\b1\s*<<\s*(?:25|26|27|28|29)\b",
                f"(16 << 20) {marker_nup}",
                src,
            )
            src, c3 = re.subn(
                r"\b(?:32|64|128|256|512)\s*\*\s*1024(?:ULL|UL|U|LL|L)?\s*\*\s*1024(?:ULL|UL|U|LL|L)?\b",
                f"(16 << 20) {marker_nup}",
                src,
            )
            src, c4 = re.subn(
                r"\b0x(?:2000000|4000000|8000000|10000000|20000000)(?:ULL|UL|U|LL|L)?\b",
                f"(16 << 20) {marker_nup}",
                src,
            )
            nup_count += c1 + c2 + c3 + c4

        if src != orig:
            p.write_text(src, encoding="utf-8")
            print(f"[PATCH] dav1d/nup ajustado em {p}")

    print(f"[INFO] Total patches: dav1d={dav1d_count}, nup={nup_count}")


if __name__ == "__main__":
    patch_nxlaunch_envs()
    patch_vk_panvk_and_shaders()
    patch_dav1d_and_nup()
        
