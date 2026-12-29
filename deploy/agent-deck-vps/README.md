# Agent Deck para VPS

Esta é a topologia pública do MVP: uma página HTTPS para conversar com Hermes
e, sob demanda, abrir o navegador visual do agente. O Camofox não publica
porta alguma no host; somente o Caddy consegue alcançá-lo pela rede Docker.

## Preparação única na VPS

1. Clone este repositório e entre em `deploy/agent-deck-vps`.
2. Copie `.env.example` para `.env`, defina `DOMAIN` e os segredos de login.
3. Gere `BROWSER_AUTH_HASH`:

   ```sh
   docker run --rm caddy:2.10-alpine caddy hash-password --plaintext 'uma-senha-forte'
   ```

4. Crie `data/hermes/.env` com as credenciais do provedor de modelo do Hermes.
   Esse arquivo fica fora do Git.

## Subir tudo

```sh
chmod +x launch.sh
./launch.sh
```

O comando baixa a revisão fixada do Camofox, preserva o perfil de navegador em
um volume Docker, monta a configuração inicial do Hermes e sobe Hermes,
Camofox e Caddy. Depois abra `https://SEU_DOMAIN`.

Na tela, o chat é o dashboard real do Hermes. O botão **Abrir navegador** abre
o noVNC do mesmo Camofox por `/browser/`, protegido por Basic Auth no Caddy.
O dashboard Hermes possui uma segunda autenticação própria: ela é obrigatória
para um serviço público e usa as variáveis `HERMES_DASHBOARD_BASIC_AUTH_*`.

## Limite intencional deste marco

Há um agente `default` e um Camofox compartilhado, com identidade persistente
por perfil Hermes. O próximo marco adiciona um controller autenticado para
criar vários agentes/workspaces e emitir links temporários por agente; não
exponha o socket Docker nem as portas `9377`, `5900` ou `6080` diretamente.
