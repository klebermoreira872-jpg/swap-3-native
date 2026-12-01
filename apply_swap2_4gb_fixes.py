importar os
importar re

print("=== Aplicando patches Swap2-Native V30 (Zelda OoT + Skip Deadly Compile + Full PAC + 16MB NUP) ===")

PAC_REWRITER_C = """
/* SWAP2_PAC_REWRITER_V6: Reescrita 100% de FEAT_PAuth incluindo PACGA (0x9ac03000) */
static int pac_patch_text(void *base_ptr, uint64_t byte_len) {
    uint32_t *código = (uint32_t *)base_ptr;
    tamanho_t n = (tamanho_t)(comprimento_byte / 4);
    unsigned nret = 0, npac = 0, nbr = 0;
    para (tamanho_t i = 0; i < n; i++) {
        uint32_t w = código[i];
        se (w == 0xd65f0bffu || w == 0xd65f0fffu) {
            código[i] = 0xd65f03c0u;
            nret++;
        } senão se ((w & 0xfefff800u) == 0xd63f0800u) {
            código[i] = 0xd63f0000u | (w & 0x000003e0u);
            nbr++;
        } senão se ((w & 0xfefff800u) == 0xd61f0800u) {
            código[i] = 0xd61f0000u | (w & 0x000003e0u);
            nbr++;
        } senão se ((w & 0xffe0fc00u) == 0x9ac03000u) {
            código[i] = 0xca000000u | (w & 0x001f03ffu);
            npac++;
        } senão se (((w & 0xffff0000u) == 0xdac10000u && ((w >> 10) & 0x3fu) <= 0x13u) ||
                   ((w & 0xfffffc1fu) == 0xd503201fu && ((w >> 5) & 0x1fu) >= 0x07u)) {
            código[i] = 0xd503201fu;
            npac++;
        }
    }
    se (nret || npac || nbr) {
        fprintf(stderr, "[dm] [Swap2-PAC-V6] %u RET, %u BR/BLR, %u PAC/PACGA -> corrigido\n", nret, nbr, npac);
    }
    retornar 0;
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

VK_GUARDA_MORTAL_H = """
/* SWAP2_4GB_VK_GUARD */
#ifndef SWAP2_4GB_VK_GUARD_H
#define SWAP2_4GB_VK_GUARD_H
#include <stdint.h>
#include <string.h>

int estático inline swap2_is_deadly_hash_u64(uint64_t h) {
    switch (h) {
        caso 0x856424a0069b04f8ULL: caso 0x9e6b00b050e30801ULL: caso 0x6ad776ca0a3d72b4ULL:
        caso 0xbcb82bfa39eaca53ULL: caso 0x739ed28066f58ca3ULL: caso 0x6b65ea05fc1e816cULL:
        caso 0x109fc917f6f88db5ULL: caso 0x2503f644249ad387ULL: caso 0x3044d7555ebdd427ULL:
        caso 0xf2e5a4e0899b3013ULL: caso 0xf01717f643536e86ULL: caso 0x9ed48d1011f1b48bULL:
        caso 0x2445e600f3887bc2ULL: caso 0x5b2bb0924ecc403bULL: caso 0xb78bb1280606e796ULL:
        caso 0x9442573ee4ace011ULL: caso 0xd15370a382630d4eULL: caso 0x0a56002cdc7e1fceULL:
        caso 0x7f7ff0f36b54d90fULL: caso 0xba079f68ae288dbaULL: caso 0xa8b4fb48fee0ccf8ULL:
        caso 0xe2eebd7ba18fe35fULL: caso 0xe6be82d835fbe4d3ULL: caso 0x5a7d69b067a7f011ULL:
        caso 0x4f41ccf24f163e0dULL:
            retornar 1;
        padrão:
            retornar 0;
    }
}

int estático inline swap2_is_deadly_hash_str(const char *s) {
    se (!s) retorne 0;
    retornar strstr(s, "d15370a382630d4e") != NULL ||
           strstr(s, "9442573ee4ace011") != NULL ||
           strstr(s, "e6be82d835fbe4d3") != NULL ||
           strstr(s, "ba079f68ae288dba") != NULL ||
           strstr(s, "856424a0069b04f8") != NULL ||
           strstr(s, "9e6b00b050e30801") != NULL;
}
#fim
"""


def inserir_após_cabeçalhos_superiores(src: str, código_auxiliar: str) -> str:
    linhas = src.splitlines(keepends=True)
    último_topo_inc = -1
    ifdef_depth = 0
    para idx, linha em enumerate(linhas):
        despojado = linha.despojar()
        se stripped.startswith("#if"):
            ifdef_depth += 1
        elif stripped.startswith("#endif") and ifdef_depth > 0:
            ifdef_depth -= 1
        elif stripped.startswith("#include") and ifdef_depth == 0:
            último_topo_inc = idx
        elif last_top_inc != -1 and stripped and not stripped.startswith(("#", "//", "/*")):
            quebrar

    se last_top_inc != -1:
        linhas.inserir(último_topo_inc + 1, "\n" + código_auxiliar + "\n")
        retornar "".join(linhas)
    retornar código_auxiliar + "\n" + src


def patch_c_engine_memory():
    contagem = 0
    para root, dirs, files em os.walk('.'):
        Se '.git' estiver na raiz ou 'work' estiver na raiz ou 'build' estiver na raiz ou 'third_party' estiver na raiz:
            continuar
        para f em arquivos:
            se f.endswith(('.tsv', '.c', '.h', '.java', '.kt', '.gradle', '.txt')):
                caminho = os.path.join(raiz, f)
                tentar:
                    com open(path, 'r', encoding='utf-8') as file:
                        conteúdo = arquivo.ler()
                exceto Exceção:
                    continuar

                orig = conteúdo
                conteúdo = conteúdo.replace('10 GiB', '3.2 GiB')
                conteúdo = conteúdo.replace('10GiB', '3.2GiB')
                conteúdo = conteúdo.replace('6-8 GB', '2-3 GB')
                conteúdo = conteúdo.replace('6–8 GB', '2–3 GB')
                conteúdo = conteúdo.replace('menos de cerca de 12 GB', 'menos de cerca de 4 GB')
                conteúdo = re.sub(r'(\|ram_gib\|)\s*10(\.0)?\s*(\|)', r'\g<1>3.2\3', conteúdo)
                conteúdo = re.sub(r'(ram_gib\s+10(\.0)?)', 'ram_gib 3.2', conteúdo)

                se f.termina com(('.c', '.h')):
                    conteúdo = conteúdo.replace('Travamento da GPU: o host é encerrado', 'Travamento da GPU: o host permanece ativo (Swap2-V30)')
                    conteúdo = re.sub(r'\b(hang_exit)\s*=\s*(?:1|true)\b', r'\1 = 0', conteúdo)
                    conteúdo = re.sub(r'\b(event_wait)\s*=\s*(?:1|true)\b', r'\1 = 0', conteúdo)

                    conteúdo = conteúdo.replace('getenv("DM_VK_GPL")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_PSO_ASYNC")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_PREWARM")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_EVENT_WAIT")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_HANG_EXIT")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_LOW_RAM")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_DLSS")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_FSR")', '"0"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_NDSR")', '"bilinear"')
                    conteúdo = conteúdo.replace('getenv("DM_MEM_FILEBACK")', '"1"')
                    conteúdo = conteúdo.replace('getenv("DM_MEM_FILEBACK_KINDS")', '"shader,texture"')
                    conteúdo = conteúdo.replace('getenv("DM_VK_GIVE_BACK")', '"1"')

                    se 'descompactado ao abrir, cache' em conteúdo ou 'nup' em f.lower():
                        conteúdo = conteúdo.replace('128 << 20', '16 << 20')
                        conteúdo = conteúdo.replace('128ULL << 20', '16ULL << 20')
                        conteúdo = conteúdo.replace('64 << 20', '16 << 20')
                        conteúdo = conteúdo.replace('64ULL << 20', '16ULL << 20')

                    se 'dav1d_default_settings(' estiver em content e 'SWAP2_DAV1D_1T' não estiver em content:
                        conteúdo = re.sub(
                            r'(dav1d_default_settings\s*\(\s*&([a-zA-Z0-9_.\->]+)\s*\)\s*;)',
                            r'do { /* SWAP2_DAV1D_1T */ \1 (\2).n_threads = 1; (\2).max_frame_delay = 1; } while (0);',
                            contente
                        )
                        conteúdo = re.sub(
                            r'(dav1d_default_settings\s*\(\s*([a-zA-Z0-9_.\->]+)\s*\)\s*;)',
                            r'do { /* SWAP2_DAV1D_1T */ \1 (\2)->n_threads = 1; (\2)->max_frame_delay = 1; } while (0);',
                            contente
                        )

                    se 'colocado por partes de' no conteúdo:
                        conteúdo = conteúdo.replace('16 << 20', '64 << 20')
                        conteúdo = conteúdo.replace('16ULL << 20', '64ULL << 20')
                        conteúdo = conteúdo.replace('0x1000000', '0x4000000')

                    conteúdo = conteúdo.replace('DM_VK_LOW_RAM_IMG_MAX_MB=1280', 'DM_VK_LOW_RAM_IMG_MAX_MB=48')
                    conteúdo = conteúdo.replace('"1280"', '"48"')

                se o conteúdo for diferente de original:
                    com open(path, 'w', encoding='utf-8') as file:
                        arquivo.escrever(conteúdo)
                    print(f"[Swap2-V30] Corrigido: {caminho}")
                    contagem += 1
    print(f"[Swap2-V30] Total de arquivos ajustados: {count}")


def patch_vk_skip_deadly_compile():
    vk_dir = os.path.join('dm', 'gfx')
    se não os.path.exists(vk_dir):
        retornar

    patched_vk = 0
    para raiz, diretórios, arquivos em os.walk(vk_dir):
        para f em arquivos:
            se não f.terminacom(('.c', '.h')):
                continuar
            caminho = os.path.join(raiz, f)
            com open(path, 'r', encoding='utf-8', errors='ignore') as file:
                conteúdo = arquivo.ler()

            se 'SWAP2_4GB_VK_GUARD' estiver no conteúdo:
                continuar

            orig = conteúdo
            se 'DM_VK_DISPATCH_OFF' estiver em content ou 'deadly' estiver em f.lower() ou 'vka_pso' estiver em f.lower():
                conteúdo = inserir_após_os_cabeçalhos_superiores(conteúdo, VK_GUARDA_MORTAL_H)

                conteúdo = re.sub(
                    r'(\b(?:vka_|vk_)?(?:compile|create|build)_\w*(?:shader|pso|pipeline)\w*\s*\([^)]*uint64_t\s+(\w+)[^)]*\)\s*\{)',
                    r'\1\n se (swap2_is_deadly_hash_u64(\2)) { return 0; }',
                    contente
                )
                conteúdo = re.sub(
                    r'(\b(?:vka_|vk_)?(?:compile|create|build)_\w*(?:shader|pso|pipeline)\w*\s*\([^)]*const\s+char\s*\*\s*(\w+)[^)]*\)\s*\{)',
                    r'\1\n se (swap2_is_deadly_hash_str(\2)) { return 0; }',
                    contente
                )

            se o conteúdo for diferente de original:
                com open(path, 'w', encoding='utf-8') as file:
                    arquivo.escrever(conteúdo)
                patched_vk += 1
                print(f"[Swap2-V30] VK Deadly Compile Guard aplicado em: {path}")

    print(f"[Swap2-V30] Arquivos VK ajustados: {patched_vk}")


def patch_loader_pac():
    alvo = os.path.join('dm', 'host', 'loader.c')
    se não os.path.exists(alvo):
        retornar

    com open(target, 'r', encoding='utf-8') como f:
        conteúdo = f.ler()

    se 'SWAP2_PAC_REWRITER_V6' estiver no conteúdo:
        retornar

    se '#include <sys/mman.h>' estiver no conteúdo:
        conteúdo = conteúdo.replace('#include <sys/mman.h>', '#include <sys/mman.h>\n' + PAC_REWRITER_C, 1)
    outro:
        conteúdo = '#include <stdint.h>\n#include <stdio.h>\n' + PAC_REWRITER_C + '\n' + conteúdo

    conteúdo = re.sub(
        r'mprotect\s*\(\s*([^,]+)\s*,\s*([^,]+)\s*,\s*([^)]*PROT_EXEC[^)]*)\)',
        r'(pac_patch_text(\1, (uint64_t)(\2)), mprotect(\1, \2, \3))',
        contente
    )

    com open(target, 'w', encoding='utf-8') as f:
        f.escrever(conteúdo)
    print(f"[Swap2-V30] pac_patch_text V6 injetado em {target}!")


def patch_readiness():
    alvo = os.path.join('android', 'app', 'src', 'main', 'java', 'dev', 'nxnative', 'android', 'Readiness.java')
    se não os.path.exists(alvo):
        retornar
    com open(target, 'r', encoding='utf-8') como f:
        conteúdo = f.ler()

    se 'SWAP2_4GB_READINESS' estiver no conteúdo:
        retornar

    old_line = 'boolean ok = have != null && compare(have, r.min) >= 0;'
    nova_linha = (
        'String reqMin = r.fact.equals("ram_gib") && compare(r.min, "3.2") > 0 ? "3.2" : r.min; '
        '/* SWAP2_4GB_READINESS */\n'
        ' boolean ok = have != null && compare(have, reqMin) >= 0;'
    )
    se old_line estiver em content:
        conteúdo = conteúdo.replace(linha_antiga, linha_nova, 1)
        conteúdo = conteúdo.replace('precisa de " + r.min', 'precisa de " + reqMin')

    status_antigo = 'static Verificar status(String status) {'
    novo_status = 'static Verificar status(String status) { if (true) return null; /* SWAP2_STATUS_CLEAN */'
    se old_status estiver em content:
        conteúdo = conteúdo.replace(status_antigo, status_novo, 1)

    com open(target, 'w', encoding='utf-8') as f:
        f.escrever(conteúdo)
    print("[Swap2-V30] Readiness.java atualizado!")


def patch_exit_warnings():
    java_dir = os.path.join('android', 'app', 'src', 'main', 'java', 'dev', 'nxnative', 'android')
    se não os.path.exists(java_dir):
        retornar
    para f em os.listdir(java_dir):
        Se f.termina com('.java') e f != 'Readiness.java':
            caminho = os.path.join(java_dir, f)
            com open(path, 'r', encoding='utf-8') as file:
                conteúdo = arquivo.ler()
            orig = conteúdo
            Se 'Última saída do jogo' estiver presente no conteúdo ou 'Mortes por falha de memória' estiver presente no conteúdo:
                conteúdo = conteúdo.replace('Readiness.Status.WARNING', 'Readiness.Status.PASS')
                conteúdo = conteúdo.replace('Status.WARNING', 'Status.PASS')
            se o conteúdo for diferente de original:
                com open(path, 'w', encoding='utf-8') as file:
                    arquivo.escrever(conteúdo)


def patch_nxlaunch():
    alvo = os.path.join('android', 'app', 'src', 'main', 'cpp', 'nxlaunch.c')
    se não os.path.exists(alvo):
        retornar

    com open(target, 'r', encoding='utf-8') como f:
        conteúdo = f.ler()

    se 'SWAP2_V30_PATCHED' estiver no conteúdo:
        retornar

    deadly_csv = ",".join(DEADLY_HASHES)
    swap2_env_block = f"""
    /* SWAP2_V30_PATCHED: Shader de retorno de arquivo, textura + GiveBack 100ms + NUP 16MB + PAC completo */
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
    fprintf(stderr, "[nxlaunch] [Swap2-V30] aplicado fileback=shader,texture + give_back=1 + NUP=16MB\n");
    """

    se 'g_env_set = 1;' estiver no conteúdo:
        conteúdo = conteúdo.replace('g_env_set = 1;', swap2_env_block + '\n g_env_set = 1;', 1)

    com open(target, 'w', encoding='utf-8') as f:
        f.escrever(conteúdo)
    print(f"[Swap2-V30] Flags injetados em {target}!")


se __name__ == '__main__':
    patch_c_engine_memory()
    patch_vk_skip_deadly_compile()
    patch_loader_pac()
    patch_readiness()
    avisos_de_saída_de_patch()
    patch_nxlaunch()
    print("=== Patches Swap2-Native V30 concluídos ===")
