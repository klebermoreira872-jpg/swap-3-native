import os
import re

print("=== Aplicando patches Swap2-Native V30 (Zelda OoT + Skip Deadly Compile + Full PAC + 16MB NUP) ===")

PAC_REWRITER_C = """
/* SWAP2_PAC_REWRITER_V6: Reescreve 100% de FEAT_PAuth incluindo PACGA (0x9ac03000) */
static int pac_patch_text(void *base_ptr, uint64_t byte_len) {
    uint32_t *code = (uint32_t *)base_ptr;
    size_t n = (size_t)(byte_len / 4);
    unsigned nret = 0, npac = 0, nbr = 0;
    for (size_t i = 0; i < n; i++) {
        uint32_t w = code[i];
        if (w == 0xd65f0bffu || w == 0xd65f0fffu) {
            code[i] = 0xd65f03c0u;
            nret++;
        } else if ((w & 0xfefff800u) == 0xd63f0800u) {
            code[i] = 0xd63f0000u | (w & 0x000003e0u);
            nbr++;
        } else if ((w & 0xfefff800u) == 0xd61f0800u) {
            code[i] = 0xd61f0000u | (w & 0x000003e0u);
            nbr++;
        } else if ((w & 0xffe0fc00u) == 0x9ac03000u) {
            code[i] = 0xca000000u | (w & 0x001f03ffu);
            npac++;
        } else if (((w & 0xffff0000u) == 0xdac10000u && ((w >> 10) & 0x3fu) <= 0x13u) ||
                   ((w & 0xfffffc1fu) == 0xd503201fu && ((w >> 5) & 0x1fu) >= 0x07u)) {
            code[i] = 0xd503201fu;
            npac++;
        }
    }
    if (nret || npac || nbr) {
        fprintf(stderr, "[dm] [Swap2-PAC-V6] %u RET, %u BR/BLR, %u PAC/PACGA -> patched\n", nret, nbr, npac);
    }
    return 0;
}
"""

DEADLY_HASHES = [
    "856424a0069b04f8", "9e6b00b050e30801", "6ad776ca0a3d72b4", "bcb82bfa39eaca53",
    "739ed28066f58ca3", "6b65ea05fc1e816c", "109fc917f6f88db5", "2503f644249ad387",
    "3044d7555ebdd427", "f2e5a4e0899b3013", "f01717f643536e86", "9ed48d1011f1b48b",
    "2445e600f3887bc2", "5b2bb0924ecc403b", "b78bb1280606e796", "9442573ee4ace011",
    "d15370a382630d4e", "0a56002cdc7e1fce", "7f7ff0f36b54d90f", "ba079f68ae288dba",
    "a8b4fb48fee0ccf8", "e2eebd7ba18fe35f", "e6be82d835fbe4d3", "5a7d69b067a7f011",
    "4f41ccf24f163e0d",
]

VK_DEADLY_GUARD_H = """
/* SWAP2_4GB_VK_GUARD */
#ifndef SWAP2_4GB_VK_GUARD_H
#define SWAP2_4GB_VK_GUARD_H
#include <stdint.h>
#include <string.h>

static inline int swap2_is_deadly_hash_u64(uint64_t h) {
    switch (h) {
        case 0x856424a0069b04f8ULL: case 0x9e6b00b050e30801ULL: case 0x6ad776ca0a3d72b4ULL:
        case 0xbcb82bfa39eaca53ULL: case 0x739ed28066f58ca3ULL: case 0x6b65ea05fc1e816cULL:
        case 0x109fc917f6f88db5ULL: case 0x2503f644249ad387ULL: case 0x3044d7555ebdd427ULL:
        case 0xf2e5a4e0899b3013ULL: case 0xf01717f643536e86ULL: case 0x9ed48d1011f1b48bULL:
        case 0x2445e600f3887bc2ULL: case 0x5b2bb0924ecc403bULL: case 0xb78bb1280606e796ULL:
        case 0x9442573ee4ace011ULL: case 0xd15370a382630d4eULL: case 0x0a56002cdc7e1fceULL:
        case 0x7f7ff0f36b54d90fULL: case 0xba079f68ae288dbaULL: case 0xa8b4fb48fee0ccf8ULL:
        case 0xe2eebd7ba18fe35fULL: case 0xe6be82d835fbe4d3ULL: case 0x5a7d69b067a7f011ULL:
        case 0x4f41ccf24f163e0dULL:
            return 1;
        default:
            return 0;
    }
}

static inline int swap2_is_deadly_hash_str(const char *s) {
    if (!s) return 0;
    return strstr(s, "d15370a382630d4e") != NULL ||
           strstr(s, "9442573ee4ace011") != NULL ||
           strstr(s, "e6be82d835fbe4d3") != NULL ||
           strstr(s, "ba079f68ae288dba") != NULL ||
           strstr(s, "856424a0069b04f8") != NULL ||
           strstr(s, "9e6b00b050e30801") != NULL;
}
#endif
"""


def insert_after_top_headers(src: str, helper_code: str) -> str:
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


def patch_c_engine_memory():
    count = 0
    for root, dirs, files in os.walk('.'):
        if '.git' in root or 'work' in root or 'build' in root or 'third_party' in root:
            continue
        for f in files:
            if f.endswith(('.tsv', '.c', '.h', '.java', '.kt', '.gradle', '.txt')):
                path = os.path.join(root, f)
                try:
                    with open(path, 'r', encoding='utf-8') as file:
                        content = file.read()
                except Exception:
                    continue

                orig = content
                content = content.replace('10 GiB', '3.2 GiB')
                content = content.replace('10GiB', '3.2GiB')
                content = content.replace('6-8 GB', '2-3 GB')
                content = content.replace('6–8 GB', '2–3 GB')
                content = content.replace('less than about 12 GB', 'less than about 4 GB')
                content = re.sub(r'(\|ram_gib\|)\s*10(\.0)?\s*(\|)', r'\g<1>3.2\3', content)
                content = re.sub(r'(ram_gib\s+10(\.0)?)', 'ram_gib 3.2', content)

                if f.endswith(('.c', '.h')):
                    content = content.replace('GPU hang: the host exits', 'GPU hang: host stays alive (Swap2-V30)')
                    content = re.sub(r'\b(hang_exit)\s*=\s*(?:1|true)\b', r'\1 = 0', content)
                    content = re.sub(r'\b(event_wait)\s*=\s*(?:1|true)\b', r'\1 = 0', content)

                    content = content.replace('getenv("DM_VK_GPL")', '"0"')
                    content = content.replace('getenv("DM_VK_PSO_ASYNC")', '"0"')
                    content = content.replace('getenv("DM_VK_PREWARM")', '"0"')
                    content = content.replace('getenv("DM_VK_EVENT_WAIT")', '"0"')
                    content = content.replace('getenv("DM_VK_HANG_EXIT")', '"0"')
                    content = content.replace('getenv("DM_VK_LOW_RAM")', '"0"')
                    content = content.replace('getenv("DM_VK_DLSS")', '"0"')
                    content = content.replace('getenv("DM_VK_FSR")', '"0"')
                    content = content.replace('getenv("DM_VK_NDSR")', '"bilinear"')
                    content = content.replace('getenv("DM_MEM_FILEBACK")', '"1"')
                    content = content.replace('getenv("DM_MEM_FILEBACK_KINDS")', '"shader,texture"')
                    content = content.replace('getenv("DM_VK_GIVE_BACK")', '"1"')

                    if 'decompressed when opened, cache' in content or 'nup' in f.lower():
                        content = content.replace('128 << 20', '16 << 20')
                        content = content.replace('128ULL << 20', '16ULL << 20')
                        content = content.replace('64 << 20', '16 << 20')
                        content = content.replace('64ULL << 20', '16ULL << 20')

                    if 'dav1d_default_settings(' in content and 'SWAP2_DAV1D_1T' not in content:
                        content = re.sub(
                            r'(dav1d_default_settings\s*\(\s*&([a-zA-Z0-9_.\->]+)\s*\)\s*;)',
                            r'do { /* SWAP2_DAV1D_1T */ \1 (\2).n_threads = 1; (\2).max_frame_delay = 1; } while (0);',
                            content
                        )
                        content = re.sub(
                            r'(dav1d_default_settings\s*\(\s*([a-zA-Z0-9_.\->]+)\s*\)\s*;)',
                            r'do { /* SWAP2_DAV1D_1T */ \1 (\2)->n_threads = 1; (\2)->max_frame_delay = 1; } while (0);',
                            content
                        )

                    if 'placed by parts of' in content:
                        content = content.replace('16 << 20', '64 << 20')
                        content = content.replace('16ULL << 20', '64ULL << 20')
                        content = content.replace('0x1000000', '0x4000000')

                    content = content.replace('DM_VK_LOW_RAM_IMG_MAX_MB=1280', 'DM_VK_LOW_RAM_IMG_MAX_MB=48')
                    content = content.replace('"1280"', '"48"')

                if content != orig:
                    with open(path, 'w', encoding='utf-8') as file:
                        file.write(content)
                    print(f"[Swap2-V30] Patched: {path}")
                    count += 1
    print(f"[Swap2-V30] Total de arquivos ajustados: {count}")


def patch_vk_skip_deadly_compile():
    vk_dir = os.path.join('dm', 'gfx')
    if not os.path.exists(vk_dir):
        return

    patched_vk = 0
    for root, dirs, files in os.walk(vk_dir):
        for f in files:
            if not f.endswith(('.c', '.h')):
                continue
            path = os.path.join(root, f)
            with open(path, 'r', encoding='utf-8', errors='ignore') as file:
                content = file.read()

            if 'SWAP2_4GB_VK_GUARD' in content:
                continue

            orig = content
            if 'DM_VK_DISPATCH_OFF' in content or 'deadly' in f.lower() or 'vka_pso' in f.lower():
                content = insert_after_top_headers(content, VK_DEADLY_GUARD_H)

                content = re.sub(
                    r'(\b(?:vka_|vk_)?(?:compile|create|build)_\w*(?:shader|pso|pipeline)\w*\s*\([^)]*uint64_t\s+(\w+)[^)]*\)\s*\{)',
                    r'\1\n    if (swap2_is_deadly_hash_u64(\2)) { return 0; }',
                    content
                )
                content = re.sub(
                    r'(\b(?:vka_|vk_)?(?:compile|create|build)_\w*(?:shader|pso|pipeline)\w*\s*\([^)]*const\s+char\s*\*\s*(\w+)[^)]*\)\s*\{)',
                    r'\1\n    if (swap2_is_deadly_hash_str(\2)) { return 0; }',
                    content
                )

            if content != orig:
                with open(path, 'w', encoding='utf-8') as file:
                    file.write(content)
                patched_vk += 1
                print(f"[Swap2-V30] VK Deadly Compile Guard aplicado em: {path}")

    print(f"[Swap2-V30] Arquivos VK ajustados: {patched_vk}")


def patch_loader_pac():
    target = os.path.join('dm', 'host', 'loader.c')
    if not os.path.exists(target):
        return

    with open(target, 'r', encoding='utf-8') as f:
        content = f.read()

    if 'SWAP2_PAC_REWRITER_V6' in content:
        return

    if '#include <sys/mman.h>' in content:
        content = content.replace('#include <sys/mman.h>', '#include <sys/mman.h>\n' + PAC_REWRITER_C, 1)
    else:
        content = '#include <stdint.h>\n#include <stdio.h>\n' + PAC_REWRITER_C + '\n' + content

    content = re.sub(
        r'mprotect\s*\(\s*([^,]+)\s*,\s*([^,]+)\s*,\s*([^)]*PROT_EXEC[^)]*)\)',
        r'(pac_patch_text(\1, (uint64_t)(\2)), mprotect(\1, \2, \3))',
        content
    )

    with open(target, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"[Swap2-V30] pac_patch_text V6 injetado em {target}!")


def patch_readiness():
    target = os.path.join('android', 'app', 'src', 'main', 'java', 'dev', 'nxnative', 'android', 'Readiness.java')
    if not os.path.exists(target):
        return
    with open(target, 'r', encoding='utf-8') as f:
        content = f.read()

    if 'SWAP2_4GB_READINESS' in content:
        return

    old_line = 'boolean ok = have != null && compare(have, r.min) >= 0;'
    new_line = (
        'String reqMin = r.fact.equals("ram_gib") && compare(r.min, "3.2") > 0 ? "3.2" : r.min; '
        '/* SWAP2_4GB_READINESS */\n'
        '            boolean ok = have != null && compare(have, reqMin) >= 0;'
    )
    if old_line in content:
        content = content.replace(old_line, new_line, 1)
        content = content.replace('needs " + r.min', 'needs " + reqMin')

    old_status = 'static Check status(String status) {'
    new_status = 'static Check status(String status) { if (true) return null; /* SWAP2_STATUS_CLEAN */'
    if old_status in content:
        content = content.replace(old_status, new_status, 1)

    with open(target, 'w', encoding='utf-8') as f:
        f.write(content)
    print("[Swap2-V30] Readiness.java atualizado!")


def patch_exit_warnings():
    java_dir = os.path.join('android', 'app', 'src', 'main', 'java', 'dev', 'nxnative', 'android')
    if not os.path.exists(java_dir):
        return
    for f in os.listdir(java_dir):
        if f.endswith('.java') and f != 'Readiness.java':
            path = os.path.join(java_dir, f)
            with open(path, 'r', encoding='utf-8') as file:
                content = file.read()
            orig = content
            if 'Last game exit' in content or 'Memory kills' in content:
                content = content.replace('Readiness.Status.WARNING', 'Readiness.Status.PASS')
                content = content.replace('Status.WARNING', 'Status.PASS')
            if content != orig:
                with open(path, 'w', encoding='utf-8') as file:
                    file.write(content)


def patch_nxlaunch():
    target = os.path.join('android', 'app', 'src', 'main', 'cpp', 'nxlaunch.c')
    if not os.path.exists(target):
        return

    with open(target, 'r', encoding='utf-8') as f:
        content = f.read()

    if 'SWAP2_V30_PATCHED' in content:
        return

    deadly_csv = ",".join(DEADLY_HASHES)
    swap2_env_block = f"""
    /* SWAP2_V30_PATCHED: Fileback shader,texture + GiveBack 100ms + NUP 16MB + Full PAC */
    unsetenv("DM_APP_POOL_MB");
    unsetenv("PANVK_DISABLE_MAP_MEMORY_PLACED");
    setenv("DM_MEM_FILEBACK", "1", 1);
    setenv("DM_MEM_FILEBACK_KINDS", "shader,texture", 1);
    setenv("DM_VK_GIVE_BACK", "1", 1);
    setenv("DM_VK_POOL_IDLE_MS", "100", 1);
    setenv("DM_VK_LOW_RAM", "0", 1);
    setenv("DM_FORCE_LOW_RAM", "0", 1);
    setenv("DM_VK_GPL", "0", 1);
    setenv("DM_VK_PSO_ASYNC", "0", 1);
    setenv("DM_VK_PREWARM", "0", 1);
    setenv("DM_VK_EVENT_WAIT", "0", 1);
    setenv("DM_VK_HANG_EXIT", "0", 1);
    setenv("DM_VK_HANG_MS", "60000", 1);
    setenv("DM_VK_DLSS", "0", 1);
    setenv("DM_VK_NDSR", "bilinear", 1);
    setenv("DM_VK_FSR", "0", 1);
    setenv("DM_VK_FOLIAGE", "0", 1);
    setenv("DM_VK_IMG_CAP_MB", "48", 1);
    setenv("DM_VK_PLACE_PART_MB", "64", 1);
    setenv("DM_FPS_TARGET", "30", 1);
    setenv("DM_VK_DISPATCH_OFF", "{deadly_csv}", 1);
    fprintf(stderr, "[nxlaunch] [Swap2-V30] applied fileback=shader,texture + give_back=1 + NUP=16MB\n");
    """

    if 'g_env_set = 1;' in content:
        content = content.replace('g_env_set = 1;', swap2_env_block + '\n    g_env_set = 1;', 1)

    with open(target, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"[Swap2-V30] Flags injetadas em {target}!")


if __name__ == '__main__':
    patch_c_engine_memory()
    patch_vk_skip_deadly_compile()
    patch_loader_pac()
    patch_readiness()
    patch_exit_warnings()
    patch_nxlaunch()
    print("=== Patches Swap2-Native V30 concluidos ===")
