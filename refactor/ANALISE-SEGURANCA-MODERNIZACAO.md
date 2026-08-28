# cBackup — Análise de Segurança e Modernização

> Documento de apoio à decisão sobre a refatoração do cBackup.
> Data da análise: 2026-08-28. Versão analisada: **1.1.2** (release de 2018).

## 1. Escopo do que foi analisado

A análise cobriu o código-fonte PHP (framework **Yii2 2.0.14.1**) extraído do
pacote `releases/1.1.2/cbackup-1.1.2.tar.gz`, com foco em:

- Armazenamento e trânsito de credenciais dos equipamentos.
- Autenticação de usuários e da API consumida pelo daemon.
- Componentes de conexão (SSH/Telnet).
- Configuração, dependências e obsolescência do stack.
- Padrões de acesso a banco (injeção de SQL) e execução de comandos.

**Importante — localização do código:** este repositório (`gustavoghpf/main`)
contém apenas **documentação e os binários de release**. O código-fonte da
aplicação não está versionado aqui; foi extraído de dentro do `.tar.gz` para
esta análise. O **daemon Java** (`bin/cbackup.jar`) vem **apenas compilado**,
sem fontes. Isso tem implicação direta no plano (ver seção 7).

## 2. Arquitetura atual (resumo)

Duas partes independentes:

1. **Interface web (PHP / Yii2)** — cadastro de equipamentos, credenciais,
   tarefas, agendamentos e visualização de backups. Expõe duas APIs REST
   (`v1` para o daemon, `v2` genérica).
2. **Daemon Java multithread** (`cbackup.jar`) — executa o trabalho pesado:
   conecta nos equipamentos por SSH/Telnet, roda os scripts de coleta e
   devolve os resultados via API `v1`.

O fluxo relevante: o daemon pede as credenciais de um nó à API web
(`GET /v1/core/get-node-credentials`), conecta no equipamento e coleta a
configuração.

Stack de front-end: Bootstrap 3.3.7, jQuery, DataTables, jQuery UI, PJAX,
SweetAlert — padrão "AdminLTE" de ~2017.

## 3. Vulnerabilidades e riscos de segurança

Severidade segundo impacto x facilidade de exploração. Referências em
`arquivo:linha` são relativas ao código extraído do release.

### 3.1 CRÍTICO — Credenciais dos equipamentos armazenadas em texto puro

`models/Credential.php` trata `ssh_password`, `telnet_password`, `snmp_read`,
`snmp_set` e `enable_password` como colunas `string` comuns, sem qualquer
criptografia em repouso. A API `v1` devolve a linha inteira em claro:

```
// modules/v1/controllers/CoreController.php:399
public function actionGetNodeCredentials($node_id)
{
    ...
    $credential = Credential::find()->where(['id' => $credentialsId])->asArray()->one();
    ...
    return $credential; // devolve senhas em texto puro
}
```

Consequência: qualquer acesso ao banco (dump, backup do MySQL, SQLi em outro
ponto, acesso de leitura de um DBA) expõe **todas as senhas de administração
da rede**. Para uma ferramenta cujo propósito é justamente guardar essas
credenciais, este é o risco número um.

### 3.2 CRÍTICO — `cookieValidationKey` fixa no código como fallback

```
// config/web.php
if (file_exists(__DIR__ . '/settings.ini')) {
    $ini = parse_ini_file(__DIR__ . '/settings.ini');
} else {
    $ini = ['cookieValidationKey' => 'gdy82VYeW2-uPceUhWbGfej1bQA2OnYPswpoNLwsY', ...];
}
```

A `settings.ini` **não acompanha o release**, então até a instalação gerar o
arquivo a aplicação usa uma chave **pública e idêntica em todas as instalações**
(está no pacote distribuído). Com a chave conhecida é possível forjar cookies
assinados e o token anti-CSRF. Deve ser sempre gerada por instância e nunca ter
um valor padrão embutido.

### 3.3 ALTO — Tokens de API gerados com PRNG não criptográfico

```
// helpers/SystemHelper.php:55
public static function generateToken()
{
    return sprintf('%04X%04X-...', mt_rand(0,0xffff), ...); // mt_rand não é seguro
}
```

Esse token é o **access_token** de autenticação da API (`models/User.php:270`)
e o token do usuário `JAVACORE` do daemon (`controllers/InstallController.php:188`).
`mt_rand()` é previsível; um atacante que observe/adivinhe o estado do PRNG pode
reconstruir tokens válidos e autenticar na API `v1`/`v2`. Deve usar
`Yii::$app->security->generateRandomString()` / `random_bytes()`.

### 3.4 ALTO — Dependências desatualizadas com CVEs conhecidas

| Componente | Versão no release | Situação |
|---|---|---|
| Yii2 | 2.0.14.1 (2018) | Muitas correções de segurança desde então (atual série 2.0.5x) |
| phpseclib | 1.0 | Série antiga; a linha suportada é a 3.x |
| PHP | declarado `>=5.4` | Fim de vida há anos; alvo mínimo hoje é 8.1+ |
| Bootstrap | 3.3.7 | Sem suporte; jQuery legado |

Agravante: o release **não traz `composer.json`/`composer.lock`**, então não há
como auditar/atualizar dependências de forma reprodutível a partir do pacote.

### 3.5 ALTO — Credenciais padrão do banco no código

```
// config/db.php
'username' => 'root',
'password' => '',
```

Padrão inseguro versionado. Deve vir de variável de ambiente/arquivo fora do
controle de versão, sem valor padrão administrativo.

### 3.6 MÉDIO — Módulos `debug` e `gii` liberados para qualquer IP

```
// config/web.php  (quando YII_ENV_DEV / YII_ENV_TEST)
$config['modules']['debug'] = ['class' => 'yii\debug\Module', 'allowedIPs' => ['*'], ...];
$config['modules']['gii']   = ['class' => 'yii\gii\Module',   'allowedIPs' => ['*']];
```

Se o ambiente for colocado por engano em `dev`/`test`, o painel de debug (que
expõe configuração, consultas e sessão) e o gerador de código Gii ficam abertos
a qualquer origem.

### 3.7 MÉDIO — Política de senha fraca e ausência de proteções de login

- `models/User.php` limita a senha do usuário a **16 caracteres**
  (`[['password'], 'string', 'max' => 16]`), o que impede passphrases fortes.
- `models/LoginForm.php` não tem **rate limiting** nem bloqueio por tentativas;
  não há 2FA. Login fica sujeito a força bruta.

### 3.8 MÉDIO — Injeção de SQL no instalador

```
// controllers/InstallController.php:238
$db->createCommand("ALTER DATABASE $dbn CHARACTER SET utf8 ...")->execute();
```

`$dbn` (nome do banco informado no formulário) é interpolado diretamente.
Exploração limitada (fluxo de instalação, operado por admin), mas é má prática
e deve ser corrigido com whitelist/quoting.

### 3.9 MÉDIO/BAIXO — Outros pontos

- `helpers/CryptHelper.php` usa RSA com padding **PKCS#1 v1.5**
  (`openssl_public_encrypt` padrão) e `die()` no meio do helper — trocar por
  OAEP e tratamento de erro adequado.
- Telnet trafega em texto puro (inerente ao protocolo); manter apenas por
  compatibilidade e sinalizar como inseguro na interface.
- Transporte das credenciais entre daemon e API depende de a comunicação ser
  local/HTTPS — precisa ser garantido e documentado.

### 3.10 Pontos positivos (a preservar)

- Acesso a banco **majoritariamente parametrizado** (ActiveRecord e `Expression`
  com bindings) — sem SQLi generalizada.
- Senha de usuário com **bcrypt** (`generatePasswordHash`).
- **RBAC** via `DbManager` e `HttpBearerAuth` + regra de papel `APICore` na API.

## 4. Dívida técnica e manutenibilidade

- Sem `composer.json`/`lock` versionado, sem testes automatizados, sem CI, sem
  análise estática (PHPStan/Psalm) e sem padronização (PHP-CS-Fixer).
- Front-end acoplado a jQuery/Bootstrap 3, difícil de evoluir.
- Daemon Java sem fontes disponíveis no pacote — bloqueio para manutenção.
- "Live Update" foi removido na 1.1.2 ("Failed in trust"), sinal de que o canal
  de atualização já era um problema.

## 5. Recomendações — Segurança (prioritárias)

1. **Criptografar credenciais em repouso.** Cifrar os campos sensíveis do
   `Credential` com chave gerenciada fora do banco (env/KMS/`libsodium`). O
   daemon recebe as credenciais apenas no momento do uso, sobre canal seguro.
2. **Remover a `cookieValidationKey` fixa.** Gerar por instância na instalação;
   sem valor padrão no código.
3. **Trocar `generateToken()`** por gerador criptográfico
   (`random_bytes`/`generateRandomString`) e rotacionar os tokens existentes.
4. **Externalizar segredos** (banco, chaves) para ambiente; nada sensível
   versionado.
5. **Atualizar o stack**: PHP 8.1+, Yii 2.0 mais recente (ou avaliar migração),
   phpseclib 3.x — com `composer.lock` versionado e varredura de dependências.
6. **Endurecer login**: política de senha forte, rate limiting/bloqueio, 2FA;
   revisar liberação de `debug`/`gii`.
7. Corrigir a interpolação no instalador e o padding RSA do `CryptHelper`.

## 6. Recomendações — Modernização

- **Backend:** reintroduzir `composer.json`/`lock`, testes (PHPUnit/Codeception),
  CI (lint + testes + análise estática), padrões PSR-12.
- **Front-end:** migrar de Bootstrap 3/jQuery para stack atual (Bootstrap 5 ou
  SPA em Vue/React consumindo a API `v2`).
- **Daemon:** localizar/recuperar os fontes do daemon Java (upstream) — sem eles
  não há manutenção real da coleta; do contrário, avaliar reescrever a coleta.

## 7. Próximos passos propostos (por fases)

**Fase 0 — Fundação (pré-requisito).**
Trazer o código-fonte da aplicação (web + daemon) para controle de versão
próprio, com `composer.json`/`lock`, CI e ambiente reproduzível. Sem isto, não
há base para refatorar com segurança.

**Fase 1 — Correções críticas de segurança.**
Itens 1 a 4 da seção 5 (credenciais em repouso, cookie key, tokens, segredos).
São mudanças pontuais e de alto impacto, aplicáveis mesmo antes de qualquer
reescrita.

**Fase 2 — Atualização do stack e blindagem.**
Itens 5 a 7 da seção 5, com testes cobrindo os fluxos de credenciais e coleta.

**Fase 3 — Modernização estrutural.**
Front-end moderno e decisão sobre o daemon (recuperar fontes vs. reescrever a
coleta focada no uso real).

## 8. Decisão de estratégia (a definir com o time)

Como o uso real é **backup de equipamentos Huawei via SSH**, há duas trilhas
possíveis, com custos e riscos bem diferentes:

- **A) Refatoração incremental** do sistema Yii2 + daemon Java existente,
  multi-fabricante. Preserva funcionalidades, mas herda toda a complexidade e
  depende de recuperar os fontes do daemon.
- **B) Reescrita enxuta** focada no caso de uso (coleta Huawei via SSH),
  com stack moderno único. Menor superfície de código e de ataque, mais fácil de
  manter, ao custo de reconstruir o que for usado de fato.

A escolha entre A e B define todo o restante do trabalho e precisa ser tomada
antes de avançar além da Fase 1.
