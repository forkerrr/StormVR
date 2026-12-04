# StormVR (fork do forkerrr)

Pacote do **PC** (driver SteamVR, app de configuração, bandeja, watcher e StormVR Gamepad). Para o app do **celular** use os APKs da
[release original v0.4](https://github.com/oluke0f-art/StormVR/releases/tag/v0.4) (este fork ainda não gera APK).

## O que muda em relação ao original
- **O VR não aparece mais sozinho na sua tela.** Antes, qualquer app que abrisse o SteamVR (o Roblox, por exemplo, mesmo em outra
  conta do Windows) fazia o StormVR abrir a tela cheia do VR e até trocar o monitor principal. Agora o headset só é criado se o
  celular estiver transmitindo quando o SteamVR inicia (`hmd_need_phone`, ligado por padrão).
- **Sessão sem celular fica ociosa:** sem headset, sem janela, sem painéis, sem portas UDP abertas (outro usuário do PC não é
  atrapalhado), sem timer de 1 ms do Windows e sem loop rodando.
- **Bandeja do Windows:** ícone ao lado do relógio (verde = VR ativo, laranja = SteamVR sem headset, azul = "abrir sozinho"
  desligado, cinza = SteamVR fechado) com estado do SteamVR/celular, abrir/fechar SteamVR, opções e atalhos.
- **Watcher:** abre o SteamVR sozinho quando o celular começa a transmitir.
- Testes automáticos num Windows real (driver, watcher, bandeja e instalador) a cada alteração.

## Como instalar
1. Feche o SteamVR e **extraia o zip inteiro**.
2. Dê dois cliques em `INSTALAR.bat` (ele acha o SteamVR sozinho; se não achar, pergunta o caminho).
3. Rode **uma vez** `SteamVR\drivers\stormvr\watcher\watcher_autostart_ligar.bat` para a bandeja iniciar com o Windows.
4. Se existir a pasta antiga `drivers\keyboardtouch`, apague-a.

Requisitos: SteamVR; **Microsoft Visual C++ Redistributable 2015-2022 (x64)** (o driver original também usa; quase todo PC com SteamVR já tem); **Python 3** (python.org, marcando "py launcher") para a bandeja e o painel WEB. O `StormVR_Gamepad` é opcional e
precisa do ViGEmBus. Detalhes no `LEIA-ME.txt`.

## Ordem de uso
Inicie o rastreamento no app do celular **antes** do SteamVR (com a bandeja ligada o SteamVR abre sozinho). Se o SteamVR já estiver
aberto sem headset, feche-o e reinicie o rastreamento no app. Para o comportamento antigo, desmarque "Só criar o headset com o
celular conectado" na bandeja (ou `hmd_need_phone=false`).

## Estado desta versão (pré-lançamento)
Compilada com o MSVC e testada automaticamente no Windows (driver com SteamVR simulado, watcher, bandeja, instalador). **Ainda não foi
validada com SteamVR + celular reais.** Limitações conhecidas: a janelinha de status do próprio SteamVR ainda pode aparecer quando um
jogo o abre; o ícone e o menu da bandeja não foram avaliados visualmente.

O código-fonte está nos arquivos automáticos desta release e no repositório. Licença: AGPL-3.0, como o projeto original.
