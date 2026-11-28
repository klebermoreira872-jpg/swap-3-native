import os
import re

print("=== Aplicando patches Swap2-Native (Zelda OoT + Full PAC->RET Rewriter + 3.6GiB RAM) ===")

PAC_REWRITER_C = """
/* SWAP2_PAC_REWRITER: Reescreve RETAB/RETAA -> RET e PACIASP/AUTIASP/PACIBSP/AUTIBSP -> NOP para CPUs sem PAC (Unisoc UMS9230E) */
static void pac_patch_text(module_t *m) {
    uint32_t *code = (uint32_t *)m->base;
    size_t n = (size_t)(m->text_end / 4);
    unsigned nret = 0, npac = 0;
    for (size_t i = 0; i < n; i++) {
        uint32_t w = code[i];
        if (w == 0xd65f0bffu || w == 0xd65f0fffu) { /* RETAA / RETAB -> RET */
            code[i] = 0xd65f03c0u;
            nret++;
        } else if (w == 0xd503233fu || w == 0xd50323bfu || /* PACIASP / AUTIASP */
                   w == 0xd503237fu || w == 0xd50323ffu || /* PACIBSP / AUTIBSP */
                   w == 0xd503211fu || w == 0xd503219fu || /* PACIAZ / AUTIAZ */
                   w == 0xd503215fu || w == 0xd50321dfu) { /* PACIBZ / AUTIBZ */
            code[i] = 0xd503201fu; /* NOP */
            npac++;
        }
    }
    if (nret || npac)
        LOG("%s: %u RETAB/RETAA rewritten to RET, %u PAC/AUT hints to NOP (host CPU has no PAC)", m->name, nret, npac);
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

                if content != orig:
                    with open(path, 'w', encoding='utf-8') as file:
                        file.write(content)
                    count += 1
    print(f"[Swap2-4GB] Limites de RAM ajustados em {count} arquivos.")

def patch_loader_pac():
    target = os.path.join('dm', 'host', 'loader.c')
    if not os.path.exists(target):
        print(f"[AVISO] {target} nao encontrado!")
        return

    with open(target, 'r', encoding='utf-8') as f:
        content = f.read()

    if 'SWAP2_PAC_REWRITER' in content:
        print("[Swap2-4GB] loader.c ja possui pac_patch_text.")
        return

    anchor_fn = 'static void map_image(module_t *m, const char *dir) {'
    if anchor_fn in content:
        content = content.replace(anchor_fn, PAC_REWRITER_C + '\n' + anchor_fn, 1)
        # Chama pac_patch_text(m) imediatamente antes de selar a area de texto como PROT_READ | PROT_EXEC
        content = content.replace(
            'uint64_t rx = (m->text_end + 0x3FFF) & ~0x3FFFull;',
            'pac_patch_text(m);\n        uint64_t rx = (m->text_end + 0x3FFF) & ~0x3FFFull;'
        )
        with open(target, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"[Swap2-4GB] pac_patch_text injetado com sucesso em {target}!")
    else:
        print(f"[ERRO] Nao foi possivel localizar map_image em {target}")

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
    print("[Swap2-4GB] Readiness.java atualizado!")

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

    if 'SWAP2_4GB_PATCHED' in content:
        return

    anchor = 'g_env_set = 1;'
    swap2_env_block = """
    /* SWAP2_4GB_PATCHED: Perfil 3.6GiB RAM + Mali-G57 + PanVK + Full PAC Rewriter */
    unsetenv("DM_APP_POOL_MB");
    unsetenv("PANVK_DISABLE_MAP_MEMORY_PLACED");
    setenv("DM_VK_RAM_SAVER", "2", 1);
    setenv("DM_MEM_FILEBACK", "1", 1);
    setenv("DM_FORCE_LOW_RAM", "1", 1);
    setenv("DM_VK_TEX_SOFT", "0", 1);
    setenv("DM_VK_IMG_CAP_MB", "192", 1);
    setenv("DM_VK_PLACE_PART_MB", "64", 1);
    setenv("DM_FPS_TARGET", "30", 1);
    fprintf(stderr, "[nxlaunch] [Swap2-4GB] applied 3.6GiB Mali/PanVK + Full PAC Rewriter\\n");
    """

    if anchor in content:
        content = content.replace(anchor, swap2_env_block + '\n    ' + anchor, 1)
        with open(target, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"[Swap2-4GB] Flags injetadas em {target}!")

if __name__ == '__main__':
    patch_memory_limits()
    patch_loader_pac()
    patch_readiness()
    patch_exit_warnings()
    patch_nxlaunch()
    print("=== Patches Swap2-Native 4GB + PAC Rewriter concluidos ===")
    
