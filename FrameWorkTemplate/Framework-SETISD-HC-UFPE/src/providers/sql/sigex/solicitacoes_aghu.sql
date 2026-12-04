SELECT
    pac.prontuario::text AS prontuario,
    pac.nome AS nome,
    soe.seq::text AS codigo_solicitacao,
    soe.criado_em AS data_solicitao,
    unf.descricao AS unidade_solicitante,
    item.ufe_ema_exa_sigla::text AS codigo_exame,
    exame.descricao AS nome_exame,
    pessoa.codigo::text AS id_funcionario,
    pessoa.nome AS nome_funcionario
FROM agh.ael_solicitacao_exames AS soe
JOIN agh.ael_item_solicitacao_exames AS item ON item.soe_seq = soe.seq
LEFT JOIN agh.ael_exames AS exame ON exame.sigla::text = item.ufe_ema_exa_sigla::text
LEFT JOIN agh.agh_unidades_funcionais AS unf ON unf.seq = soe.unf_seq
LEFT JOIN agh.agh_atendimentos AS atendimento ON atendimento.seq = soe.atd_seq
LEFT JOIN agh.aip_pacientes AS pac ON pac.codigo = atendimento.pac_codigo
LEFT JOIN agh.rap_servidores AS servidor
    ON servidor.matricula = soe.ser_matricula AND servidor.vin_codigo = soe.ser_vin_codigo
LEFT JOIN agh.rap_pessoas_fisicas AS pessoa ON pessoa.codigo = servidor.pes_codigo
WHERE (unf.descricao LIKE :unit_prefix OR unf.descricao LIKE :unit_alias)
    AND soe.criado_em >= :start_at
    AND soe.criado_em < :end_at
ORDER BY soe.criado_em, soe.seq, item.ufe_ema_exa_sigla
LIMIT :row_limit
