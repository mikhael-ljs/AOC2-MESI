from enum import Enum

class Estado(Enum):
    M = "M"
    E = "E"
    S = "S"
    I = "I"

class Linha:
    def __init__(self):
        self.tag = None
        self.estado = Estado.I

class Cache:
    def __init__(self, num_entradas, tamanho_linha):
        self.num_entradas = num_entradas
        self.tamanho_linha = tamanho_linha
        self.linhas = [Linha() for _ in range(num_entradas)]
        self.bits_offset = tamanho_linha.bit_length() - 1
        self.bits_indice = num_entradas.bit_length() - 1

    def decompor(self, endereco):
        bloco = endereco // self.tamanho_linha
        indice = bloco % self.num_entradas
        tag = bloco // self.num_entradas
        return tag, indice

    def buscar(self, endereco):
        tag, indice = self.decompor(endereco)
        linha = self.linhas[indice]
        hit = (linha.tag == tag and linha.estado != Estado.I)
        return tag, indice, linha, hit

class ControladorCache:
    def __init__(self, id, cache, bus):
        self.id = id
        self.cache = cache
        self.bus = bus
        self.hits=0
        self.misses=0
        self.invalidacoes=0

    #O método seguinte atualiza a memória com o valor modificado da linha que será substituída, se houver valor modificado (estado M)
    def writeback_substituicao (self, linha):
        if linha.estado == Estado.M:
            self.bus.memoria.writebacks+=1
            return True
        return False

    def escrever (self, endereco):
        tag, indice, linha, hit = self.cache.buscar(endereco)

        estado_anterior = linha.estado if hit else Estado.I #Se a linha buscada não estiver na cache, recebe o estado I (convenção)
        houve_writeback = False
        #Como em nem todos os casos ocorre o snoop, foi necessário inicializar essa variável com os valores-padrão
        resultado_snoop = {
            "tinha_copia": False,
            "writeback": False,
            "cache_to_cache": False,
            "transicoes": [],
        }
        
        if hit:
            self.hits+=1
            if linha.estado == Estado.S:
                resultado_snoop = self.bus.snoop(self.id, "BusWr", endereco) #Aciona o snoop para invalidar as linhas compartilhadas presentes em outras caches
            linha.estado = Estado.M
        else:
            self.misses+=1
            houve_writeback = self.writeback_substituicao(linha)
            resultado_snoop = self.bus.snoop(self.id, "BusRdWr", endereco) #Invalida a linha em outras caches que a compartilha
            linha.tag = tag
            linha.estado = Estado.M

        novo_estado = linha.estado

        #Retorna um resumo das mudanças feitas, para compor o relatório posteriormente
        return self.registrar("W", endereco, hit, indice, tag, estado_anterior, novo_estado, houve_writeback, resultado_snoop)

    def ler (self, endereco):
        tag, indice, linha, hit = self.cache.buscar(endereco)

        estado_anterior = linha.estado if hit else Estado.I
        houve_writeback = False
        resultado_snoop = {
            "tinha_copia": False,
            "writeback": False,
            "cache_to_cache": False,
            "transicoes": [],
        }

        if hit:
            self.hits+=1
        else:
            self.misses+=1
            houve_writeback = self.writeback_substituicao(linha)
            resultado_snoop = self.bus.snoop(self.id, "BusRd", endereco) #Provoca o write-back das outras caches caso elas tenham o dado modificado, e as atualiza para o estado S
            linha.tag = tag
            linha.estado = Estado.E if not resultado_snoop["tinha_copia"] else Estado.S #Se não houverem outras caches com cópia da linha, então a cache atual, ao ler, passa a ser exclusiva (estado E)

        novo_estado = linha.estado
        return self.registrar ("R", endereco, hit, indice, tag, estado_anterior, novo_estado, houve_writeback, resultado_snoop)

    
    #Retorna um pequeno registro das modificações provocadas pela instrução atual, que será necessário para construir o relatório posteriormente
    def registrar (self, tipo_inst, endereco, hit, indice, tag, estado_anterior, novo_estado, houve_writeback, resultado_snoop):
        return {
            "core" : self.id,
            "tipo" : tipo_inst,
            "endereco" : endereco,
            "hit" : hit,
            "linha" : indice,
            "tag" : tag,
            "transicao" : f"{estado_anterior.value} -> {novo_estado.value}",
            "writeback" : houve_writeback,
            "snoop" : resultado_snoop,
        }
    

class Processador:
    def __init__(self, id, controlador_cache):
        self.id = id
        self.controlador_cache = controlador_cache

    def ler(self, endereco):
        return self.controlador_cache.ler(endereco)

    def escrever(self, endereco):
        return self.controlador_cache.escrever(endereco)


class Memoria:
    def __init__(self):
        self.writebacks = 0
        
class Bus:

    def __init__(self, memoria):
        self.memoria = memoria
        self.processadores = []
        self.controladores = []
        self.transacao = None
        self.instrucao_processador = None
        self.instrucao_tipo = None
        self.instrucao_endereco = None
        self.relatorio = []


    def instrucao(self, processador, tipo, endereco):
        endereco = int(endereco, 16)
        self.instrucao_processador = processador
        self.instrucao_tipo = tipo
        self.instrucao_endereco = endereco

        if tipo == "W":
            registro = self.processadores[processador].escrever(endereco)
        else:
            registro = self.processadores[processador].ler(endereco)

        self.relatorio.append(registro)

    def snoop(self, origem, transacao, endereco):
        resultado = {
            "tinha_copia": False,
            "writeback": False,
            "cache_to_cache": False,
            "transicoes": [],
        }

        for i, controlador in enumerate(self.controladores):
            if i == origem:
                continue
            tag, indice = controlador.cache.decompor(endereco)
            linha = controlador.cache.linhas[indice]

            if linha.tag != tag or linha.estado == Estado.I:
                continue

            resultado["tinha_copia"] = True
            antigo = linha.estado

            if transacao == "BusRd":
                if antigo == Estado.M:
                    resultado["writeback"] = True
                    self.memoria.writebacks += 1
                if antigo in (Estado.M, Estado.E):
                    resultado["cache_to_cache"] = True
                linha.estado = Estado.S

            else:
                if antigo == Estado.M:
                    resultado["writeback"] = True
                    self.memoria.writebacks += 1
                    if transacao == "BusRdWr":
                        resultado["cache_to_cache"] = True
                linha.estado = Estado.I
                controlador.invalidacoes += 1

            resultado["transicoes"].append(f"Core {i}: {antigo.value} -> {linha.estado.value}")

        return resultado

def main() -> None:
    
    open("relatorio.txt", "w").close()

    relatorio = open("relatorio.txt", "a", encoding="utf-8")

    arquivos = {
    4: "core4.txt",
    8: "core8.txt",
    16: "core16.txt"
    }

    for numero_cores in [4, 8, 16]:
      
        nome_arquivo = arquivos[numero_cores]
        
        for numero_linhas in [16, 32, 64]:

            for tamanho_linhas in [64, 128]:
                
                memoria = Memoria()
                bus = Bus(memoria)
                caches = [Cache(numero_linhas, tamanho_linhas) for _ in range(numero_cores)]
                controladores = [ControladorCache(i, caches[i], bus)for i in range(numero_cores)]
                processadores = [Processador(i, controladores[i])for i in range(numero_cores)]
               
                bus.controladores = controladores
                bus.processadores = processadores

                with open(nome_arquivo, 'r') as arquivo:

                    for linha in arquivo:

                        core, tipo, endereco = linha.split()
                        core = int(core, 16)

                        bus.instrucao(core, tipo, endereco)

                
                total_hits = sum(c.hits for c in controladores)
                total_miss = sum(c.misses for c in controladores)
                total_writebacks = memoria.writebacks
                total_invalidacoes = sum(c.invalidacoes for c in controladores)
                taxa_erro = (total_miss / (total_hits + total_miss) * 100) if (total_hits + total_miss) > 0 else 0

                print(f"Configuraçao: {numero_cores} núcleos\nEntradas: {numero_linhas} linhas por cache\nTamanho: {tamanho_linhas} bytes por linha", file=relatorio)

                print(f"Taxa de erro: {taxa_erro:.2f}%", file=relatorio)
                print(f"Write-backs: {total_writebacks}", file=relatorio)
                print(f"Invalidações: {total_invalidacoes}\n", file=relatorio)


                print(bus.relatorio, file=relatorio)

                print("\n", file=relatorio)


if __name__ == "__main__":

    main()