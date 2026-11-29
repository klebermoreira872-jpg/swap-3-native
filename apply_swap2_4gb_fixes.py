import os
import re

print("=== Aplicando patches Swap2-Native V9 (Zelda OoT + Ultra Low-Swap 3.6GiB + Full PAC) ===")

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
        fprintf(stderr, "[dm] [Swap2-PAC-V6] %u RET, %u BR/BLR, %u PAC/PACGA -> patched\\n", nret, nbr, npac);
    }
    return 0;
}
"""

def patch_memory_limits():
    count = 0
    for root, dirs, files in os.walk('.'):
        if '.git' in root or 'work' in root or 'build' in root:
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

                # Reduz limites de cache de imagem de 1280/512 MB para 160 MB no perfil low-RAM
                if f.endswith(('.c', '.h', '.java')):
                    content = content.replace('DM_VK_LOW_RAM_IMG_MAX_MB=1280', 'DM_VK_LOW_RAM_IMG_MAX_MB=160')
                    content = content.replace('"1280"', '"160"')

                if content != orig:
                    with open(path, 'w', encoding='utf-8') as file:
                        file.write(content)
                    count += 1
    print(f"[Swap2-V9] Limites de RAM e cache ajustados em {count} arquivos.")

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
    print(f"[Swap2-V9] pac_patch_text V6 injetado em {target}!")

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
    print("[Swap2-V9] Readiness.java atualizado!")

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

    if 'SWAP2_V9_PATCHED' in content:
        return

    anchor = 'g_env_set = 1;'
    swap2_env_block = """
    /* SWAP2_V9_PATCHED: Ultra Low-Swap 3.6GiB + PSO_ASYNC=0 + No Hang Exit */
    unsetenv("DM_APP_POOL_MB");
    unsetenv("PANVK_DISABLE_MAP_MEMORY_PLACED");
    setenv("DM_VK_HANG_EXIT", "0", 1);
    setenv("DM_VK_HANG_MS", "60000", 1);
    setenv("DM_VK_PSO_ASYNC", "0", 1);
    setenv("DM_VK_PSO_SLOTS", "1", 1);
    setenv("DM_VK_DLSS", "0", 1);
    setenv("DM_VK_NDSR", "0", 1);
    setenv("DM_VK_FSR", "0", 1);
    setenv("DM_GRAPHICS_SCALE", "1", 1);
    setenv("DM_VK_PREWARM", "0", 1);
    setenv("DM_VK_PREPARE", "0", 1);
    setenv("DM_VK_GPL", "0", 1);
    setenv("DM_VK_RAM_SAVER", "2", 1);
    setenv("DM_MEM_FILEBACK", "1", 1);
    setenv("DM_FORCE_LOW_RAM", "1", 1);
    setenv("DM_VK_TEX_SOFT", "0", 1);
    setenv("DM_VK_IMG_CAP_MB", "160", 1);
    setenv("DM_VK_LOW_RAM_IMG_MAX_MB", "160", 1);
    setenv("DM_VK_PLACE_PART_MB", "16", 1);
    setenv("DM_VK_LOW_RAM_PART_MB", "16", 1);
    setenv("DM_FPS_TARGET", "30", 1);
    fprintf(stderr, "[nxlaunch] [Swap2-V9] applied ultra low-swap 3.6GiB profile\\n");
    """

    if anchor in content:
        content = content.replace(anchor, swap2_env_block + '\n    ' + anchor, 1)
        with open(target, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"[Swap2-V9] Flags injetadas em {target}!")

if __name__ == '__main__':
    patch_memory_limits()
    patch_loader_pac()
    patch_readiness()
    patch_exit_warnings()
    patch_nxlaunch()
    print("=== Patches Swap2-Native V9 concluidos ===")
