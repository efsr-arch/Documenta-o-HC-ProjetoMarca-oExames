import { identidadesDemo } from '../data/acessoSigexDemo';

interface CredencialDemo {
  senha: string;
  identidadeId: string;
}

// Credenciais sintéticas exclusivas da variante de demonstração.
const credenciais: readonly CredencialDemo[] = [
  { senha: 'marcadora123', identidadeId: 'demo-marcadora' },
  { senha: 'marcadora123', identidadeId: 'demo-marcadora-b' },
  { senha: 'marcadora123', identidadeId: 'demo-marcadora-c' },
  { senha: 'coord123', identidadeId: 'demo-coordenadora' },
  { senha: 'admin', identidadeId: 'demo-setisd' },
  { senha: 'senha-demo', identidadeId: 'demo-inativa' },
  { senha: 'senha-demo', identidadeId: 'demo-sem-vinculo' },
  { senha: 'recusa123', identidadeId: 'demo-acesso-recusado' },
];

/** Retorna o vínculo sintético conhecido apenas para credenciais válidas e demo habilitada. */
export function autenticarDemo(
  usuario: string,
  senha: string,
  demoHabilitada = true,
): { identidadeId: string } | null {
  if (!demoHabilitada || !usuario || !senha) return null;
  const identidade = identidadesDemo.find(item => item.usuario === usuario);
  const registro = credenciais.find(item => item.identidadeId === identidade?.id && item.senha === senha);
  if (!registro) return null;
  return { identidadeId: registro.identidadeId };
}
