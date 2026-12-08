interface CredencialDemo {
  usuario: string;
  senha: string;
  identidadeId: string;
}

// Credenciais sintéticas exclusivas da variante de demonstração.
const credenciais: readonly CredencialDemo[] = [
  { usuario: 'marcadora01', senha: 'marcadora123', identidadeId: 'demo-marcadora' },
  { usuario: 'marcadora02', senha: 'marcadora123', identidadeId: 'demo-marcadora-b' },
  { usuario: 'coordenadora', senha: 'coord123', identidadeId: 'demo-coordenadora' },
  { usuario: 'admin', senha: 'admin', identidadeId: 'demo-setisd' },
  { usuario: 'inativa', senha: 'senha-demo', identidadeId: 'demo-inativa' },
  { usuario: 'sem-vinculo', senha: 'senha-demo', identidadeId: 'demo-sem-vinculo' },
  { usuario: 'recusa-demo', senha: 'recusa123', identidadeId: 'demo-acesso-recusado' },
];

/** Retorna o vínculo sintético conhecido apenas para credenciais válidas e demo habilitada. */
export function autenticarDemo(
  usuario: string,
  senha: string,
  demoHabilitada = true,
): { identidadeId: string } | null {
  if (!demoHabilitada || !usuario || !senha) return null;
  const registro = credenciais.find(item => item.usuario === usuario && item.senha === senha);
  if (!registro) return null;
  return { identidadeId: registro.identidadeId };
}
