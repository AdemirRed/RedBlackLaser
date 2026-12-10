"""Controle da máquina (Etapa 14/15) no simulador GRBL: liberar, mover, enquadrar, enviar trabalho, pausar, parar."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from redblack import conexao as cx  # noqa: E402
from tests.test_conexao import conectar, rodar  # noqa: E402


class ControleTest(unittest.TestCase):
    def setUp(self):
        self.sim, self.tr, self.c = conectar()
        self.assertEqual(self.c.estado, cx.CONECTADO)

    def test_sem_liberar_nada_move(self):
        for fn in (lambda: self.c.jog(10, 0), lambda: self.c.ir_para(5, 5), lambda: self.c.desbloquear(),
                   lambda: self.c.iniciar_trabalho("G1 X1 F100\n")):
            with self.assertRaises(cx.ComandoProibido):
                fn()
        self.assertNotIn(b"$J=", self.tr.escrito)
        self.c.parar()  # parar é sempre permitido
        self.assertIn(bytes([0x18]), self.tr.escrito)

    def test_jog_e_enquadrar_sem_laser(self):
        self.c.habilitar_controle(True)
        self.c.jog(10, 5, 6000)
        rodar(self.c, 1.0)
        self.assertEqual(tuple(round(v, 3) for v in self.sim.pos), (10.0, 5.0))
        self.c.enquadrar(10, 5, 40, 25, 6000)
        rodar(self.c, 3.0)
        self.assertEqual(tuple(round(v, 3) for v in self.sim.pos), (10.0, 5.0))  # voltou ao começo
        self.assertEqual(self.sim.comprimento_com_laser(), 0.0)  # enquadrar nunca liga o laser
        self.assertTrue(all(s.potencia == 0 for s in self.sim.trilha))

    def test_contorno_das_pecas_passa_pela_borda(self):
        self.c.habilitar_controle(True)
        tri = [(10, 10), (50, 10), (30, 40), (10, 10)]
        quad = [(60, 10), (80, 10), (80, 30), (60, 30), (60, 10)]
        self.c.contornar_pecas([quad, tri], 0, 6000)  # laser desligado
        for _ in range(400):
            self.c.tick(0.05)
            if self.c.trabalho != cx.TRABALHO_RODANDO:
                break
        self.assertEqual(self.c.trabalho, cx.TRABALHO_FIM)
        self.assertEqual(self.sim.comprimento_com_laser(), 0.0)
        fins = {(round(s.destino[0], 2), round(s.destino[1], 2)) for s in self.sim.trilha}
        self.assertTrue({(50.0, 10.0), (30.0, 40.0), (80.0, 30.0), (60.0, 30.0)} <= fins)  # passou nos cantos
        self.c.contornar_pecas([tri], potencia_pct=50, feed=6000, s_max=1000)  # pediu 50 %: limita a 5 %
        self.assertIn("M4 S50", self.c._job)

    def test_contorno_das_pecas_vazio_recusa(self):
        self.c.habilitar_controle(True)
        with self.assertRaises(cx.ComandoProibido):
            self.c.contornar_pecas([], 0)

    def test_comandos_fora_da_lista_recusados(self):
        self.c.habilitar_controle(True)
        with self.assertRaises(cx.ComandoProibido):
            self.c._linha_controle("$32=0")
        with self.assertRaises(cx.ComandoProibido):
            self.c.iniciar_trabalho("G1 X1 F100\n$32=0\n")  # comando de sistema dentro do trabalho

    def test_trabalho_completo_com_buffer(self):
        self.c.habilitar_controle(True)
        linhas = ["G21", "G90", "M4 S0"] + [f"G1 X{10 + (k % 2) * 20} Y{5 + k * 0.5} S500 F3000" for k in range(60)]
        linhas += ["M5 S0", "G0 X0 Y0"]
        self.c.iniciar_trabalho("; teste\n" + "\n".join(linhas) + "\n")
        self.assertEqual(self.c.trabalho, cx.TRABALHO_RODANDO)
        maximo = 0
        for _ in range(4000):
            self.c.tick(0.05)
            maximo = max(maximo, sum(self.c._job_pend))
            if self.c.trabalho != cx.TRABALHO_RODANDO:
                break
        self.assertEqual(self.c.trabalho, cx.TRABALHO_FIM)
        self.assertLessEqual(maximo, cx.RX_BUFFER)  # nunca estoura o buffer do GRBL
        self.assertGreater(self.sim.comprimento_com_laser(), 500)  # gravou de verdade (no simulador)
        self.assertFalse(self.sim.emitindo)  # terminou com o laser apagado
        self.assertEqual(self.c.progresso, 0.0)

    def test_erro_no_meio_apaga_o_laser_na_hora(self):
        """Erro no meio de um CORTE em M3: pausar deixaria o laser aceso parado queimando — tem que ser reset."""
        self.c.habilitar_controle(True)
        self.c.iniciar_trabalho("G21\nG90\nM3 S850\nG1 X20 Y0 F600\nG2 X30 Y10 I5 J5\nG1 X40 Y0\nM5\n")
        rodar(self.c, 0.3)
        self.assertEqual(self.c.trabalho, cx.TRABALHO_ERRO)  # G2 dá error:20 no simulador
        depois_do_erro = self.tr.escrito.split(b"G2 X30")[1]
        self.assertIn(bytes([0x18]), depois_do_erro)  # reset na hora
        self.assertEqual(self.c._job_i, len(self.c._job))  # e não vai mandar mais nada
        queimou = self.sim.emissao_parada_s
        rodar(self.c, 3.0)
        self.assertFalse(self.sim.emitindo)
        self.assertEqual(self.sim.emissao_parada_s, queimou)  # nenhum segundo de laser parado depois do erro
        self.assertEqual(self.c.estado, cx.CONECTADO)

    def test_pausa_em_m3_apaga_o_laser(self):
        self.c.habilitar_controle(True)
        self.c.iniciar_trabalho("G21\nG90\nM3 S850\nG1 X100 Y0 F600\nG1 X100 Y50\nM5\n")
        rodar(self.c, 1.0)
        self.c.pausar()
        rodar(self.c, 1.0)
        self.assertIn(bytes([0x9E]), self.tr.escrito)
        self.assertFalse(self.sim.emitindo)
        antes = self.sim.emissao_parada_s
        rodar(self.c, 2.0)
        self.assertEqual(self.sim.emissao_parada_s, antes)  # pausado e apagado
        self.c.retomar()
        rodar(self.c, 0.5)
        self.assertTrue(self.sim.emitindo)  # retomar religa
        self.c.parar()

    def test_pausa_que_o_firmware_nao_apaga_vira_reset(self):
        """Firmware que ignora 0x9E: laser M3 ficaria aceso parado na pausa — repete 3x e então reseta."""
        original = self.sim._tempo_real
        self.sim._tempo_real = lambda b: None if b == 0x9E else original(b)
        self.c.habilitar_controle(True)
        self.c.iniciar_trabalho("G21\nG90\nM3 S850\nG1 X100 Y0 F600\nG1 X100 Y50\n")  # sem M5: o simulador o aplica ao ler
        rodar(self.c, 1.0)
        self.c.pausar()
        rodar(self.c, 4.0)
        self.assertEqual(self.tr.escrito.count(bytes([0x9E])), 3)
        self.assertIn(bytes([0x18]), self.tr.escrito)  # desistiu e resetou
        self.assertFalse(self.sim.emitindo)

    def test_pausar_retomar_e_parar_durante_trabalho(self):
        self.c.habilitar_controle(True)
        self.c.iniciar_trabalho("G21\nG90\nM4 S500\nG1 X100 Y0 F600\nG1 X100 Y50\nM5\n")
        rodar(self.c, 1.0)
        self.c.pausar()
        self.assertEqual(self.c.trabalho, cx.TRABALHO_PAUSADO)
        x = self.sim.pos[0]
        rodar(self.c, 2.0)
        self.assertAlmostEqual(self.sim.pos[0], x, places=6)  # parado na pausa
        self.c.retomar()
        rodar(self.c, 1.0)
        self.assertGreater(self.sim.pos[0], x)
        self.c.parar()
        self.assertEqual(self.c.trabalho, cx.TRABALHO_ERRO)
        rodar(self.c, 2.0)
        self.assertFalse(self.sim.emitindo)
        self.assertEqual(self.c.estado, cx.CONECTADO)  # reiniciou e reidentificou, nada retomado

    def test_ar_e_enquadrar_com_laser_fraco(self):
        self.c.habilitar_controle(True)
        self.c.ar(True)
        rodar(self.c, 0.5)
        self.assertIn(b"M8\n", self.tr.escrito)
        self.c.enquadrar_com_laser(10, 10, 30, 20, potencia_pct=50, feed=6000, s_max=1000)  # pediu 50 %: limita a 5 %
        self.assertIn("M4 S50", self.c._job)
        for _ in range(400):
            self.c.tick(0.05)
            if self.c.trabalho != cx.TRABALHO_RODANDO:
                break
        self.assertEqual(self.c.trabalho, cx.TRABALHO_FIM)
        self.assertAlmostEqual(self.sim.comprimento_com_laser(), 60, delta=1)  # perímetro 2×(20+10) com laser
        self.assertTrue(all(sg.potencia <= 50 for sg in self.sim.trilha))
        self.assertFalse(self.sim.emitindo)

    def test_parar_destrava_e_alarme_de_verdade_nao(self):
        self.c.habilitar_controle(True)
        self.c.iniciar_trabalho("G21\nG90\nM4 S300\nG1 X100 Y0 F600\nM5\n")
        rodar(self.c, 1.0)
        self.c.parar()  # reset no meio do movimento: o GRBL volta em ALARM:3
        rodar(self.c, 3.0)
        self.assertEqual(self.c.status.estado, "Idle")  # desbloqueou sozinho
        self.c.jog(10, 0, 6000)
        rodar(self.c, 1.0)
        self.assertEqual(self.c.status.estado, "Idle")
        self.assertAlmostEqual(self.c.posicao[0] - 0, self.sim.pos[0], places=3)
        # alarme que NÃO veio do Parar (ex.: limite): continua travado e avisa
        self.sim._alarme(2)
        rodar(self.c, 1.0)
        self.c.jog(5, 0, 6000)
        rodar(self.c, 1.0)
        self.assertEqual(self.c.ultimo_erro_comando, "error:9")
        self.assertIn("Desbloquear", self.c.log[-1][1] + " ".join(t for _, t in self.c.log[-6:]))
        self.c.desbloquear()
        rodar(self.c, 1.0)
        self.c.jog(5, 0, 6000)
        rodar(self.c, 1.0)
        self.assertEqual(self.c.ultimo_erro_comando, "")

    def test_posicao_do_cabecote(self):
        self.c.habilitar_controle(True)
        self.c.jog(12, 7, 6000)
        rodar(self.c, 1.0)
        self.assertEqual(tuple(round(v, 3) for v in self.c.posicao), (12.0, 7.0))
        self.c._receber("<Idle|MPos:20.000,10.000,0.000|FS:0,0|WCO:5.000,2.000,0.000>")
        self.assertEqual(self.c.posicao, (15.0, 8.0))  # posição do trabalho = máquina − origem


class ReferenciaNoTrabalhoTest(unittest.TestCase):
    def test_referencia_no_meio_e_continua(self):
        """A cada X s o envio para num deslocamento sem laser, espera Idle, faz $H, rearma o laser e continua."""
        sim, tr, c = conectar({22: 1})
        c.habilitar_controle(True)
        c.desbloquear()
        rodar(c, 0.5)
        c.homing()  # só referencia no meio se a posição já é a real
        rodar(c, 5.0)
        self.assertTrue(c.referenciada)
        c.definir_origem(-50.0, -40.0)  # origem do trabalho fora do home: G54 = (50, 40)
        rodar(c, 1.0)
        self.assertEqual(sim.wco, (50.0, 40.0))
        sim.zera_origem_no_home = True  # o pior caso: firmware que apaga o G54 a cada $H
        linhas = ["G21", "G90", "M4 S0"]
        for i in range(60):  # 60 riscos de 20 mm a 1200 mm/min (1 s cada): mais que o planejador do GRBL guarda
            linhas += [f"G0 X10 Y{i + 1}", f"G1 X30 Y{i + 1} S500 F1200"]
        NL = "\n"
        c.iniciar_trabalho(NL.join(linhas + ["M5"]) + NL, referenciar_a_cada_s=10.0)
        escrito_antes = len(tr.escrito)
        rodar(c, 150.0)
        self.assertEqual(c.trabalho, cx.TRABALHO_FIM)
        self.assertGreaterEqual(c.referencias_no_trabalho, 2)
        depois = bytes(b for b in tr.escrito[escrito_antes:] if b != ord("?")).split(b"\n")  # "?" = status no meio
        i_h = depois.index(b"$H")
        self.assertEqual(depois[i_h + 1], b"G10 L2 P1 X50.000 Y40.000")  # regrava a origem de antes do $H
        self.assertEqual(depois[i_h + 2], b"M4")              # rearma o laser
        self.assertTrue(depois[i_h - 1].startswith(b"G1"))    # parou depois de um risco
        self.assertTrue(depois[i_h + 3].startswith(b"G0"))    # e volta por um deslocamento sem laser
        self.assertEqual(sim.wco, (50.0, 40.0))               # a gravação não mudou de lugar
        self.assertEqual(sum(ln.startswith(b"G1X30") for ln in depois), 60)  # nada pulado nem repetido (cabo: compacto)

    def test_conta_tempo_real_com_tela_lenta(self):
        """Tela ocupada: o tick chega a cada 2 s de relógio, mas diz dt=0,05. Tem que referenciar pelo tempo real."""
        from unittest import mock
        sim, tr, c = conectar({22: 1})
        c.habilitar_controle(True)
        c.desbloquear()
        rodar(c, 0.5)
        c.homing()  # só referencia no meio se a posição já é a real
        rodar(c, 5.0)
        self.assertTrue(c.referenciada)
        c.iniciar_trabalho("".join(f"G0 X10 Y{i}\nG1 X30 Y{i} S500 F1200\n" for i in range(1, 60)),
                           referenciar_a_cada_s=10.0)
        relogio = [1000.0]
        with mock.patch.object(cx.time, "monotonic", lambda: relogio[0]):
            for _ in range(10):  # 10 ticks "lentos" = 20 s reais, só 0,5 s somando dt
                relogio[0] += 2.0
                c.tick(0.05)
        self.assertGreaterEqual(c._reref_t, 10.0)

    def test_sem_referencia_antes_nao_referencia_no_meio(self):
        """Só desbloqueada ($X), a posição é a de onde ligou: um $H no meio deslocaria o resto da gravação."""
        sim, tr, c = conectar({22: 1})
        c.habilitar_controle(True)
        c.desbloquear()
        rodar(c, 0.5)
        self.assertFalse(c.referenciada)
        c.iniciar_trabalho("".join(f"G0 X10 Y{i}\nG1 X30 Y{i} S500 F1200\n" for i in range(1, 40)),
                           referenciar_a_cada_s=5.0)
        escrito_antes = len(tr.escrito)
        rodar(c, 80.0)
        self.assertEqual(c.trabalho, cx.TRABALHO_FIM)
        self.assertNotIn(b"$H", bytes(tr.escrito[escrito_antes:]))
        self.assertEqual(c.referencias_no_trabalho, 0)

    def test_sem_fim_de_curso_recusa(self):
        sim, tr, c = conectar()
        c.habilitar_controle(True)
        with self.assertRaises(cx.ComandoProibido):
            c.iniciar_trabalho("G0 X1 Y1\n", referenciar_a_cada_s=600)


if __name__ == "__main__":
    unittest.main()


class AvisoNaTelaTest(unittest.TestCase):
    """Alarme / reinício no meio do trabalho viram aviso com o motivo (antes a máquina "parava do nada")."""

    def _trabalhando(self):
        sim, tr, c = conectar()
        c.habilitar_controle(True)
        c.desbloquear()
        rodar(c, 0.5)
        linhas = ["G21", "G90", "M4 S0"] + [f"G1 X{10 + i} Y10 S500 F600" for i in range(40)] + ["M5"]
        c.iniciar_trabalho("\n".join(linhas) + "\n")
        rodar(c, 1.0)
        self.assertEqual(c.trabalho, cx.TRABALHO_RODANDO)
        c.aviso = None
        return c

    def test_alarme_com_codigo_explica_o_motivo(self):
        c = self._trabalhando()
        c._receber("ALARM:1")
        self.assertEqual(c.trabalho, cx.TRABALHO_ERRO)
        self.assertIn("ALARME 1", c.aviso[0])
        self.assertIn("Fim de curso", c.aviso[0])
        self.assertIn("Retomar interrompido", c.aviso[1])

    def test_placa_reiniciou_sozinha(self):
        c = self._trabalhando()
        c._receber("Grbl 1.1h ['$' for help]")
        self.assertEqual(c.trabalho, cx.TRABALHO_ERRO)
        self.assertIn("REINICIOU", c.aviso[0])

    def test_alarme_sem_codigo_no_status(self):
        c = self._trabalhando()
        c._receber("<Alarm|MPos:10.000,10.000,0.000|FS:0,0>")
        self.assertEqual(c.trabalho, cx.TRABALHO_ERRO)
        self.assertIn("ALARME", c.aviso[0])

    def test_parar_do_usuario_nao_vira_aviso(self):
        c = self._trabalhando()
        c.parar()
        c._receber("ALARM:3")
        c._receber("Grbl 1.1h ['$' for help]")
        self.assertIsNone(c.aviso)
