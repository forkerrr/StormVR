# StormVR (fork do forkerrr)

Instalador do **PC** (driver do SteamVR, bandeja, watcher, painel WEB e StormVR Gamepad).

**App do celular (novo visual):** o `StormVR-app-….apk` desta release. Instale no celular (o Android pede para permitir "instalar de fonte
desconhecida"). Se você tem o app do projeto original, **desinstale-o antes**: as assinaturas são diferentes. Por enquanto o APK é assinado com
uma chave gerada em cada build, então **para atualizar para uma versão mais nova, desinstale a anterior** (as configurações do app são perdidas).
Os APKs do projeto original continuam na [release v0.4](https://github.com/oluke0f-art/StormVR/releases/tag/v0.4).

## Como instalar
Baixe o **`StormVR-Setup-….exe`** e dê dois cliques. Pronto:
- acha o SteamVR sozinho (inclusive em outra biblioteca do Steam) e fecha o SteamVR se estiver aberto;
- **apaga sozinho** o driver antigo `drivers\keyboardtouch` (causaria controles duplicados);
- instala tudo com o **próprio Python** (não precisa instalar nada) e cria os atalhos no **Menu Iniciar**;
- liga a bandeja junto com o Windows (opcional, pode desmarcar);
- aparece em **Aplicativos e recursos**; desinstalar apaga tudo. Atualizar é só rodar o instalador novo por cima.

Silencioso: `StormVR-Setup.exe /VERYSILENT /STEAMVR="D:\Steam\steamapps\common\SteamVR"`.
Requisito: Microsoft Visual C++ Redistributable 2015-2022 (x64), o mesmo que o driver original já usava e que quase todo PC com SteamVR tem.

## O que muda em relação ao original
- **O VR não aparece mais sozinho na sua tela.** Antes, qualquer app que abrisse o SteamVR (o Roblox, por exemplo, mesmo em outra
  conta do Windows) fazia o StormVR abrir a tela cheia do VR e até trocar o monitor principal. Agora o headset só é criado se o
  celular estiver transmitindo quando o SteamVR inicia (`hmd_need_phone`, ligado por padrão).
- **Sessão sem celular fica ociosa:** sem headset, janela, painéis, portas UDP abertas (outro usuário do PC não é atrapalhado),
  timer de 1 ms do Windows e loop rodando.
- **Bandeja do Windows:** ícone ao lado do relógio (verde = VR ativo, laranja = SteamVR sem headset, azul = "abrir sozinho"
  desligado, cinza = SteamVR fechado) com estado do SteamVR/celular, abrir/fechar SteamVR, opções e atalhos.
- **Watcher:** abre o SteamVR sozinho quando o celular começa a transmitir.
- Testes automáticos num Windows real a cada alteração: driver, watcher, bandeja e o próprio instalador (instalar, atualizar com
  tudo aberto, detectar outra biblioteca do Steam, desinstalar).

## Novidades desta versão
- **Sem tela preta** ao abrir/fechar o headset: o driver não reorganiza mais os monitores do Windows (a troca do monitor principal agora é opcional).
- **Nunca cobre o seu monitor:** sem monitor virtual do Apollo o headset não é criado, e a bandeja espera o monitor aparecer para abrir o SteamVR.
- **SteamVR sem uso fecha sozinho** (some a presença "SteamVR" no Discord); nunca mexe em quem usa outro headset.
- **App do celular novo** (visual redesenhado, ícones, tela inicial mais direta) e **acha o PC sozinho**, sem digitar IP.
- **Erro 403 do Apollo** agora explica a causa (falta a permissão "Launch Apps" para o aparelho em Apollo > Clients).

## Ordem de uso
Inicie o rastreamento no app do celular **antes** do SteamVR (com a bandeja ligada o SteamVR abre sozinho). Se o SteamVR já estiver
aberto sem headset, feche-o e reinicie o rastreamento no app. Para o comportamento antigo, desmarque "Só criar o headset com o
celular conectado" no menu da bandeja (ou `hmd_need_phone=false`).

## Estado desta versão (pré-lançamento)
Compilada com o MSVC e testada automaticamente no Windows. **Ainda não foi validada com SteamVR + celular reais.** Limitações: a
janelinha de status do próprio SteamVR ainda pode aparecer quando um jogo o abre; o painel desktop em tkinter (`painel_python`) não vai
no instalador (o painel WEB e o app de configuração no VR cobrem o mesmo papel); o visual da bandeja não foi avaliado por uma pessoa.

Código-fonte nos arquivos automáticos desta release e no repositório. Licença: AGPL-3.0, como o projeto original.
