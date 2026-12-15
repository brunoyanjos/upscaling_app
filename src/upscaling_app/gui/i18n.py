"""Interface translations (English source, Brazilian Portuguese).

Usage::

    from upscaling_app.gui.i18n import tr
    tr("Oil properties")                       # → "Propriedades do óleo" in pt_BR
    tr("{filled} of {total}", filled=1, total=3)

English text is the key, so a string with no translation simply shows in
English. The window calls ``set_language`` and rebuilds itself when the user
switches language; the choice is stored in QSettings like the text size.

Numbers keep the dot as decimal separator in every language, matching the
input validators.

To translate a new string: wrap it in ``tr(...)`` and add the same English
text as a key in ``_PT_BR`` below.
"""

from __future__ import annotations

LANGUAGES = ("en", "pt_BR")
DEFAULT_LANGUAGE = "en"
LANGUAGE_LABELS = {"en": "EN", "pt_BR": "PT-BR"}
LANGUAGE_NAMES = {"en": "English", "pt_BR": "Português (Brasil)"}

_PT_BR: dict[str, str] = {
    # Shell
    "Scientific toolkit": "Kit científico",
    "MODELLING": "MODELAGEM",
    "Modelling": "Modelagem",
    "SSDI · Prediction": "SSDI · Predição",
    "SSMD": "SSMD",
    "Distributions": "Distribuições",
    "Soon": "Em breve",
    "Coming later": "Disponível em breve",
    "{name}, current page": "{name}, página atual",
    "{name}, coming later": "{name}, disponível em breve",
    "Upscaling logo": "Logo do Upscaling",
    "Research application · v0.1": "Aplicação de pesquisa · v0.1",
    "{count} calibration modes": "{count} modos de calibração",
    "Text size": "Tamanho do texto",
    "Text size {scale} percent": "Tamanho do texto {scale} por cento",
    "Display text at {scale}% of the base size": "Exibir o texto a {scale}% do tamanho base",
    "Language": "Idioma",
    "Field-scale prediction": "Predição em escala de campo",
    "Configure the SSDI correlation using persisted calibration parameters.":
        "Configure a correlação SSDI usando parâmetros de calibração salvos.",
    "Upscaling App | SSDI Prediction": "Upscaling App | Predição SSDI",
    # Oil properties
    "Oil properties": "Propriedades do óleo",
    "Specify the oil properties at the relevant release conditions.":
        "Informe as propriedades do óleo nas condições de liberação.",
    "Register oil": "Cadastrar óleo",
    "Oil registration will be available in a future version.":
        "O cadastro de óleos estará disponível em uma versão futura.",
    "Oil registration is coming soon. For now, select Custom oil to enter "
    "properties manually. Custom properties will not be saved as a registered oil.":
        "O cadastro de óleos chega em breve. Por enquanto, selecione Óleo "
        "personalizado para inserir as propriedades manualmente. Propriedades "
        "personalizadas não são salvas como óleo cadastrado.",
    "Dismiss information": "Fechar aviso",
    "Oil": "Óleo",
    "Custom oil": "Óleo personalizado",
    "Select oil. Current: {name}": "Selecionar óleo. Atual: {name}",
    "Search by oil ID or name…": "Buscar por ID ou nome do óleo…",
    "Search oils": "Buscar óleos",
    "Custom oil — enter the properties manually.":
        "Óleo personalizado — insira as propriedades manualmente.",
    "Estimated dynamic viscosity — 20°C: {mu20} mPa·s  |  40°C: {mu40} mPa·s  |  "
    "50°C: {mu50} mPa·s.  Estimated using density at 15°C. "
    "Enter the viscosity at release conditions.":
        "Viscosidade dinâmica estimada — 20°C: {mu20} mPa·s  |  40°C: {mu40} mPa·s  |  "
        "50°C: {mu50} mPa·s.  Estimada a partir da massa específica a 15°C. "
        "Informe a viscosidade nas condições de liberação.",
    "Oil density": "Massa específica do óleo",
    "Dynamic viscosity": "Viscosidade dinâmica",
    "Interfacial tension": "Tensão interfacial",
    # Property assistant
    "Property assistant": "Assistente de propriedades",
    "Estimate viscosity or use laboratory IFT references.":
        "Estime a viscosidade ou use referências de IFT de laboratório.",
    "Select a registered oil to enable reference tools.":
        "Selecione um óleo cadastrado para habilitar as ferramentas de referência.",
    "Open reference tools": "Abrir ferramentas de referência",
    "Select a registered oil first": "Selecione um óleo cadastrado primeiro",
    "Available": "Disponível",
    "Locked": "Bloqueado",
    "Toggle property assistant": "Abrir ou fechar o assistente de propriedades",
    "Collapse property assistant": "Recolher assistente de propriedades",
    "Expand property assistant": "Expandir assistente de propriedades",
    "Estimate stabilized-oil viscosity between 20 and 50°C, or enter the viscosity manually.":
        "Estime a viscosidade do óleo estabilizado entre 20 e 50°C, ou informe a viscosidade manualmente.",
    "Oil temperature": "Temperatura do óleo",
    "e.g. 35": "ex.: 35",
    "Estimate μ": "Estimar μ",
    "Select a registered oil to estimate viscosity.":
        "Selecione um óleo cadastrado para estimar a viscosidade.",
    "Enter a valid oil temperature.": "Informe uma temperatura do óleo válida.",
    "Registered oil properties not found.": "Propriedades do óleo cadastrado não encontradas.",
    "Estimated viscosity at {temperature}°C: {mu} mPa·s. Stabilized-oil estimate, "
    "using reference viscosities derived with density at 15°C. "
    "Not corrected for dissolved gas.":
        "Viscosidade estimada a {temperature}°C: {mu} mPa·s. Estimativa para óleo "
        "estabilizado, usando viscosidades de referência derivadas da massa específica "
        "a 15°C. Sem correção para gás dissolvido.",
    "Interfacial tension · Laboratory references": "Tensão interfacial · Referências de laboratório",
    "Untreated": "Sem tratamento",
    "Use reference": "Usar referência",
    "Select a registered oil to view laboratory references.":
        "Selecione um óleo cadastrado para ver as referências de laboratório.",
    "Source discrepancy detected for this oil. Automatic IFT reference use is temporarily disabled.":
        "Divergência entre fontes detectada para este óleo. O uso automático da "
        "referência de IFT está temporariamente desativado.",
    "No laboratory reference for this treatment.":
        "Não há referência de laboratório para este tratamento.",
    "Laboratory IFT: {value} mN/m  ·  {condition}": "IFT de laboratório: {value} mN/m  ·  {condition}",
    "Untreated oil, seawater, 50°C": "Óleo sem tratamento, água do mar, 50°C",
    "1% dispersant premixed in oil, seawater, 50°C":
        "1% de dispersante pré-misturado no óleo, água do mar, 50°C",
    # Calibration
    "Calibration model": "Modelo de calibração",
    "Select a calibrated model. No fitting or optimization is performed here.":
        "Selecione um modelo calibrado. Nenhum ajuste ou otimização é feito aqui.",
    "Calibration: {name}": "Calibração: {name}",
    "SINTEF": "SINTEF",
    "Reference": "Referência",
    "Global": "Global",
    "10 oils": "10 óleos",
    "Retained": "Retido",
    "7 oils": "7 óleos",
    "Oil-wise": "Por óleo",
    "Needs an oil": "Requer um óleo",
    "Not for this oil": "Indisponível p/ este óleo",
    "Oil {oil_id}": "Óleo {oil_id}",
    "oil {oil_id}": "óleo {oil_id}",
    "SINTEF Reference": "Referência SINTEF",
    "Global — 10 oils": "Global — 10 óleos",
    "Retained — 7 oils": "Retido — 7 óleos",
    "Select a registered oil to enable the Oil-wise calibration.":
        "Selecione um óleo cadastrado para habilitar a calibração por óleo.",
    "No persisted Oil-wise calibration is available for this oil.":
        "Não há calibração por óleo salva para este óleo.",
    "Oil-wise calibration available for {oil}. Coefficients fitted to this oil only.":
        "Calibração por óleo disponível para {oil}. Coeficientes ajustados apenas a este óleo.",
    "Original SINTEF reference parameters.": "Parâmetros de referência originais do SINTEF.",
    "Global calibration using the full population of 10 oils.":
        "Calibração global usando a população completa de 10 óleos.",
    "Calibration based on the selected population of 7 oils. "
    "Its validation results do not automatically generalize to other oils.":
        "Calibração baseada na população selecionada de 7 óleos. Os resultados de "
        "validação não se generalizam automaticamente para outros óleos.",
    "Oil-wise calibration for {oil}. Fitted to laboratory data for this oil; "
    "field-scale validity is not established.":
        "Calibração por óleo para {oil}. Ajustada aos dados de laboratório deste óleo; "
        "a validade em escala de campo não está estabelecida.",
    "Select an oil with an Oil-wise calibration.": "Selecione um óleo com calibração por óleo.",
    "Coefficient A": "Coeficiente A",
    "Coefficient B": "Coeficiente B",
    "·  Loaded once at startup": "·  Carregado uma vez na inicialização",
    # Release conditions
    "Release conditions": "Condições de liberação",
    "Configure the release geometry and operating conditions. Initial values are illustrative.":
        "Configure a geometria de liberação e as condições operacionais. "
        "Os valores iniciais são ilustrativos.",
    "Nozzle diameter": "Diâmetro do bocal",
    "Oil flow rate": "Vazão de óleo",
    "Local GOR": "RGO local",
    "Gas density at release": "Massa específica do gás na liberação",
    "e.g. {value}": "ex.: {value}",
    "Required if GOR > 0": "Obrigatório se RGO > 0",
    "Required because GOR > 0": "Obrigatório porque RGO > 0",
    "m³/day": "m³/dia",
    # Prediction panel
    "SSDI prediction": "Predição SSDI",
    "Median droplet diameter from the selected calibration and release conditions.":
        "Diâmetro mediano de gotas a partir da calibração e das condições de liberação selecionadas.",
    "PREDICTED D50": "D50 PREVISTO",
    "Not calculated yet": "Ainda não calculado",
    "INPUTS": "ENTRADAS",
    "Calibration": "Calibração",
    "Complete": "Completo",
    "{filled} of {total}": "{filled} de {total}",
    "Fill the {count} missing input to run the prediction.":
        "Preencha a {count} entrada que falta para rodar a predição.",
    "Fill the {count} missing inputs to run the prediction.":
        "Preencha as {count} entradas que faltam para rodar a predição.",
    "All inputs are set.": "Todas as entradas estão preenchidas.",
    "Predict D50": "Prever D50",
    "Calculating…": "Calculando…",
    "DIMENSIONLESS GROUPS": "GRUPOS ADIMENSIONAIS",
    "Reynolds number": "Número de Reynolds",
    "Weber number": "Número de Weber",
    "Capillary number": "Número capilar",
    "D50 / nozzle diameter = {ratio}": "D50 / diâmetro do bocal = {ratio}",
    "Outside laboratory nozzle range": "Fora da faixa de bocais do laboratório",
    "The selected nozzle diameter ({diameter} mm) is outside the {low}–{high} mm "
    "laboratory range. This prediction is an extrapolation and has not been "
    "validated for field-scale conditions.":
        "O diâmetro do bocal selecionado ({diameter} mm) está fora da faixa de "
        "laboratório de {low}–{high} mm. Esta predição é uma extrapolação e não foi "
        "validada para condições de escala de campo.",
    "Laboratory-domain validation": "Validação no domínio de laboratório",
    "The nozzle diameter is within the laboratory range of {low}–{high} mm. "
    "Other operating conditions may still be outside the calibration domain.":
        "O diâmetro do bocal está dentro da faixa de laboratório de {low}–{high} mm. "
        "Outras condições operacionais ainda podem estar fora do domínio de calibração.",
    # Navigation
    "SSDI · Batch": "SSDI · Lote",
    "Upscaling App | SSDI Batch": "Upscaling App | Lote SSDI",
    # Batch page
    "Batch prediction": "Predição em lote",
    "Predict D50 for several oils at once, under the same calibration and release conditions.":
        "Preveja o D50 de vários óleos de uma vez, com a mesma calibração e as mesmas "
        "condições de liberação.",
    "SSDI batch": "Lote SSDI",
    "Shared conditions": "Condições compartilhadas",
    "Applied to every oil in the batch.": "Valem para todos os óleos do lote.",
    "Each oil’s own fit": "Ajuste próprio",
    "Run batch": "Rodar lote",
    "Oils with missing inputs are skipped and marked in the table.":
        "Óleos com entradas faltando são pulados e marcados na tabela.",
    "Oils ready": "Óleos prontos",
    "Check values": "Revise os valores",
    "Run 1 oil": "Rodar 1 óleo",
    "Run {count} oils": "Rodar {count} óleos",
    "Calculating {done} of {total}…": "Calculando {done} de {total}…",
    "Export CSV": "Exportar CSV",
    "Export Excel": "Exportar Excel",
    "Exports one row per oil: inputs, D50, D50/D and status.":
        "Exporta uma linha por óleo: entradas, D50, D50/D e status.",
    "Export results": "Exportar resultados",
    "Excel workbook (*.xlsx)": "Pasta de trabalho do Excel (*.xlsx)",
    "CSV file (*.csv)": "Arquivo CSV (*.csv)",
    "Excel export needs the openpyxl package. Use CSV instead.":
        "A exportação para Excel precisa do pacote openpyxl. Use CSV.",
    "Could not save the file: {error}": "Não foi possível salvar o arquivo: {error}",
    "Saved to {name}.": "Salvo em {name}.",
    "Oils and results": "Óleos e resultados",
    "Edit properties in the table. D50 is calculated at the shared nozzle diameter.":
        "Edite as propriedades na tabela. O D50 é calculado no diâmetro de bocal compartilhado.",
    "Add registered oil": "Adicionar óleo cadastrado",
    "Add custom oil": "Adicionar óleo personalizado",
    "All registered oils are in the batch": "Todos os óleos cadastrados já estão no lote",
    "No oils yet. Add a registered oil or a custom one to start.":
        "Nenhum óleo ainda. Adicione um óleo cadastrado ou personalizado para começar.",
    "Custom oil {number}": "Óleo personalizado {number}",
    "Oil name": "Nome do óleo",
    "Registered": "Cadastrado",
    "Custom": "Personalizado",
    "Density · kg/m³": "Massa específica · kg/m³",
    "Viscosity · mPa·s": "Viscosidade · mPa·s",
    "IFT · mN/m": "IFT · mN/m",
    "D50 · mm": "D50 · mm",
    "D50 / D": "D50 / D",
    "Status": "Status",
    "Remove {name}": "Remover {name}",
    "Remove from batch": "Remover do lote",
    "Missing {fields}": "Falta {fields}",
    "density": "massa específica",
    "viscosity": "viscosidade",
    "IFT": "IFT",
    "No Oil-wise calibration": "Sem calibração por óleo",
    "Ready": "Pronto",
    "Error": "Erro",
    "Extrapolated": "Extrapolado",
    "Within lab range": "Na faixa do laboratório",
    "Extrapolated:": "Extrapolado:",
    "{diameter} mm is outside the {low}–{high} mm laboratory nozzle range for every oil in this batch.":
        "{diameter} mm está fora da faixa de bocais do laboratório ({low}–{high} mm) para "
        "todos os óleos deste lote.",
    # Automatic calibration
    "Automatic": "Automático",
    "automatic": "automático",
    "Manual": "Manual",
    "Automatic (recommended)": "Automático (recomendado)",
    "Best per oil": "Melhor por óleo",
    "Chosen automatically for each oil from validation results.":
        "Escolhido automaticamente para cada óleo a partir dos resultados de validação.",
    "Global calibration": "Calibração global",
    "Oil-wise calibration": "Calibração por óleo",
    "Selected manually.": "Selecionado manualmente.",
    "Best for {oil}: {improvement} lower error than the global model when "
    "predicting the larger nozzle and gas experiments.":
        "Melhor para {oil}: erro {improvement} menor que o do modelo global ao "
        "prever os experimentos com bocal maior e com gás.",
    "Best for {oil}: the oil-wise fit was not clearly better than the global "
    "model when predicting the larger nozzle and gas experiments.":
        "Melhor para {oil}: o ajuste por óleo não foi claramente melhor que o modelo "
        "global ao prever os experimentos com bocal maior e com gás.",
    "Best for {oil}: the oil-wise fit was less reliable than the global model "
    "when the dispersant treatment changes.":
        "Melhor para {oil}: o ajuste por óleo foi menos confiável que o modelo "
        "global quando o tratamento com dispersante muda.",
    "Custom oils have no experiments to compare, so the global calibration is used.":
        "Óleos personalizados não têm experimentos para comparar, então a "
        "calibração global é usada.",
    "No validation results for this oil yet, so the global calibration is used.":
        "Ainda não há resultados de validação para este óleo, então a calibração "
        "global é usada.",
    "Custom oils always use the global calibration: there are no experiments of "
    "the oil to validate an oil-wise fit.":
        "Óleos personalizados sempre usam a calibração global: não há experimentos "
        "do óleo para validar um ajuste por óleo.",
    "Run “upscaling analyze ssdi selection” to compute the automatic choice. "
    "Until then the global calibration is used.":
        "Rode “upscaling analyze ssdi selection” para calcular a escolha automática. "
        "Até lá, a calibração global é usada.",
    "This oil is not in the validation results.":
        "Este óleo não está nos resultados de validação.",
    "Advanced settings": "Configurações avançadas",
    "Expanded": "Expandido",
    "Collapsed": "Recolhido",
    "Calibration mode": "Modo de calibração",
    "Automatic choice": "Escolha automática",
    "Why Oil-wise for this oil": "Por que calibração por óleo para este óleo",
    "Why Global for this oil": "Por que calibração global para este óleo",
    "Both methods were refitted without some of this oil’s experiments and asked "
    "to predict them. Lower error is better.":
        "Os dois métodos foram reajustados sem alguns experimentos deste óleo e "
        "tiveram que prevê-los. Quanto menor o erro, melhor.",
    "Test": "Teste",
    "Needs": "Exige",
    "Result": "Resultado",
    "Larger nozzle and gas": "Bocal maior e gás",
    "Closer predictions": "Previsões mais próximas",
    "Treatment changes": "Mudança de tratamento",
    "{count} held-out experiments": "{count} experimentos retirados",
    "Same {count} experiments": "Os mesmos {count} experimentos",
    "{value} lower": "{value} menor",
    "{value} higher": "{value} maior",
    "{wins} of {total}": "{wins} de {total}",
    "≥ {value} lower error": "erro ≥ {value} menor",
    "≥ {wins} of {total}": "≥ {wins} de {total}",
    "≤ {value}× global": "≤ {value}× o global",
    "Passed": "Atendido",
    "Not met": "Não atendido",
    "Error: log-RMSE of D50 on experiments hidden from the fit. Custom oils "
    "always use the global calibration.":
        "Erro: log-RMSE do D50 nos experimentos retirados do ajuste. Óleos "
        "personalizados sempre usam a calibração global.",
    # Validation messages
    "Enter a valid value for {label}.": "Informe um valor válido para {label}.",
    "{label} must be finite.": "O valor de {label} deve ser finito.",
    "{label} must be positive.": "O valor de {label} deve ser positivo.",
    "nozzle diameter": "diâmetro do bocal",
    "oil flow rate": "vazão de óleo",
    "local GOR": "RGO local",
    "oil density": "massa específica do óleo",
    "dynamic viscosity": "viscosidade dinâmica",
    "interfacial tension": "tensão interfacial",
    "gas density": "massa específica do gás",
    "Calibration not loaded: {version}": "Calibração não carregada: {version}",
    # Droplet stability (F95)
    "Droplet stability": "Estabilidade das gotas",
    "Droplet stability correction": "Correção de estabilidade das gotas",
    "Caps D50 where rising droplets would break up again. Optional.": "Limita o D50 onde as gotas, ao subir, voltariam a se quebrar. Opcional.",
    "Off. The D50 shown is the jet-breakup prediction.": "Desligada. O D50 mostrado é a previsão de quebra no jato.",
    "Off. D50 is the jet-breakup prediction.": "Desligada. O D50 é a previsão de quebra no jato.",
    "Not available: the F95 catalogue is not loaded.": "Indisponível: o catálogo de F95 não foi carregado.",
    "The F95 catalogue is not loaded.": "O catálogo de F95 não foi carregado.",
    "Run 'upscaling analyze distributions f95 selection' and 'upscaling database bundle', then restart the app.": "Rode 'upscaling analyze distributions f95 selection' e 'upscaling database bundle' e reabra o app.",
    "Treatment": "Tratamento",
    "Dispersant (SSDI)": "Dispersante (SSDI)",
    "Dispersant": "Dispersante",
    "{name} treatment": "Tratamento de {name}",
    "Matches your IFT reference: {name}": "Igual à sua referência de IFT: {name}",
    "Your IFT reference is for {name}; check the treatment.": "Sua referência de IFT é de {name}; confira o tratamento.",
    "F95 · D95 / D50": "F95 · D95 / D50",
    "Max stable diameter · mm": "Diâmetro máximo estável · mm",
    "D50 limit · mm": "D50 limite · mm",
    "F95 calibration": "Calibração do F95",
    "Automatic (recommended)": "Automático (recomendado)",
    "Mechanism-wise": "Por mecanismo",
    "Oil-Mechanism-wise": "Por óleo e mecanismo",
    "Mechanism": "Mecanismo",
    "Oil-Mechanism": "Óleo-mecanismo",
    "{model} F95": "F95 · {model}",
    "F95 choice": "Escolha do F95",
    "custom oils": "óleos customizados",
    "untreated": "sem tratamento",
    "with dispersant": "com dispersante",
    "held-out release conditions": "condições de liberação deixadas de fora",
    "held-out oils": "óleos deixados de fora",
    "Best for {subject} {treatment}: {value} lower F95 error than the {baseline} value when predicting {held_out}.": "Melhor para {subject} {treatment}: erro de F95 {value} menor que o valor {baseline} ao prever {held_out}.",
    "No more specific F95 passed the tests for {subject} {treatment}, so the global value from all measured distributions is used.": "Nenhum F95 mais específico passou nos testes para {subject} {treatment}; por isso é usado o valor global de todas as distribuições medidas.",
    "Chosen manually. The automatic choice for {subject} {treatment} is {model}.": "Escolhido manualmente. A escolha automática para {subject} {treatment} é “{model}”.",
    "Why {model} for {subject} {treatment}": "Por que “{model}” para {subject} {treatment}",
    "Why not {model} for {subject} {treatment}": "Por que não “{model}” para {subject} {treatment}",
    "Each F95 was refitted without one release condition (3 mm, 2 mm, 2 mm with gas) and asked to predict it. Lower error is better.": "Cada F95 foi reajustado sem uma condição de liberação (3 mm, 2 mm, 2 mm com gás) e usado para prevê-la. Erro menor é melhor.",
    "Each F95 was refitted without one oil and asked to predict it. Lower error is better.": "Cada F95 foi reajustado sem um óleo e usado para prevê-lo. Erro menor é melhor.",
    "F95 error": "Erro do F95",
    "D50 limit error": "Erro do D50 limite",
    "Relative, same experiments": "Relativo, mesmos experimentos",
    "≥ {value} lower": "≥ {value} menor",
    "≤ {value}× {model}": "≤ {value}× {model}",
    "≥ {wins} of {count}": "≥ {wins} de {count}",
    "{wins} of {count}": "{wins} de {count}",
    "{candidate} also passed, but {chosen} is more specific and passed too.": "“{candidate}” também passou, mas “{chosen}” é mais específico e passou também.",
    "{candidate} was also tested against {baseline} and not chosen: {reasons}.": "“{candidate}” também foi testado contra “{baseline}” e não foi escolhido: {reasons}.",
    "{error} error, {minimum} lower needed": "erro {error}, era preciso {minimum} menor",
    "closer on {wins} of {count}, {required} needed": "mais próximo em {wins} de {count}, eram precisos {required}",
    "D50 limit error {ratio}×, at most {maximum}× allowed": "erro do D50 limite {ratio}×, o máximo é {maximum}×",
    "Custom oils have no oil-specific F95; Oil-Mechanism-wise is unavailable.": "Óleos customizados não têm F95 próprio; Por óleo e mecanismo fica indisponível.",
    "Oil-Mechanism-wise F95 needs a registered oil.": "O F95 por óleo e mecanismo exige um óleo cadastrado.",
    "Enter oil density and IFT to see the limit.": "Informe a densidade e a IFT do óleo para ver o limite.",
    "Seawater at the release depth": "Água do mar na profundidade da liberação",
    "Used only for the stability limit; the jet prediction is unchanged.": "Usada só no limite de estabilidade; a previsão do jato não muda.",
    "Water density": "Densidade da água",
    "Water viscosity": "Viscosidade da água",
    "water density": "densidade da água",
    "water viscosity": "viscosidade da água",
    "How the limit is computed": "Como o limite é calculado",
    "Quantity": "Grandeza",
    "Formula": "Fórmula",
    "Value": "Valor",
    "Peak diameter": "Diâmetro de pico",
    "Max stable diameter": "Diâmetro máximo estável",
    "D95 of the jet prediction": "D95 da previsão do jato",
    "Stability ratio": "Razão de estabilidade",
    "Run the prediction to see these values.": "Rode a previsão para ver estes valores.",
    "dmax follows Brandvik et al. (2021): 1.8 × dP with dispersant, 3.3 × dP untreated. F95 comes from 180 measured distributions; its selection is retrospective on laboratory data and not validated at field scale.": "O dmax segue Brandvik et al. (2021): 1,8 × dP com dispersante, 3,3 × dP sem tratamento. O F95 vem de 180 distribuições medidas; a escolha dele é retrospectiva, com dados de laboratório, e não foi validada em escala de campo.",
    "Jet breakup (modified Weber)": "Quebra no jato (Weber modificado)",
    "Stability limit · dmax / F95": "Limite de estabilidade · dmax / F95",
    "Limited by droplet stability": "Limitado pela estabilidade das gotas",
    "Within the stability limit": "Dentro do limite de estabilidade",
    "Off": "Desligada",
    "On · F95 {value}": "Ligada · F95 {value}",
    "Check settings": "Confira os ajustes",
    "Applied to every row. Each row’s treatment picks its F95 and stability factor.": "Vale para todas as linhas. O tratamento de cada linha define o F95 e o fator de estabilidade dela.",
    "Automatic uses the laboratory selection for each oil and treatment. Custom oils never get an oil-specific F95.": "O automático usa a seleção de laboratório para cada óleo e tratamento. Óleos customizados nunca recebem um F95 próprio.",
    "No F95 catalogue": "Sem catálogo de F95",
    "No oil-specific F95": "Sem F95 do óleo",
    "jet {value}": "jato {value}",
    "limit {value}": "limite {value}",
    "Limited": "Limitado",
    "Within limit": "No limite",
    # SSMD page
    "SSMD · Prediction": "SSMD · Predição",
    "SSMD · Batch": "SSMD · Lote",
    "Upscaling App | SSMD Prediction": "Upscaling App | Predição SSMD",
    "Mechanical dispersion": "Dispersão mecânica",
    "Predict the field-scale D50 when a subsea water jet breaks up the release (SSMD).":
        "Preveja o D50 em escala de campo quando um jato d'água submarino fragmenta o vazamento (SSMD).",
    "No dispersant is applied in SSMD, so the untreated IFT is used both for the jet and for the reduction factor.":
        "No SSMD não há dispersante, então a IFT sem tratamento é usada tanto no jato quanto no fator de redução.",
    "SSMD calibrations are not loaded.": "As calibrações do SSMD não foram carregadas.",
    "Run 'upscaling ssmd global', 'upscaling ssmd oil-wise' and 'upscaling database bundle', then restart the app.":
        "Rode 'upscaling ssmd global', 'upscaling ssmd oil-wise' e 'upscaling database bundle' e reabra o app.",
    # SSMD calibration
    "The same calibration is used for every oil. Nothing is fitted here.":
        "A mesma calibração é usada para todos os óleos. Nenhum ajuste é feito aqui.",
    "Chosen automatically for each oil. Nothing is fitted here.":
        "Escolhida automaticamente para cada óleo. Nenhum ajuste é feito aqui.",
    "Untreated jet · D50 before the water jet": "Jato sem tratamento · D50 antes do jato d'água",
    "SSDI calibration for untreated oil, as on the SSDI page":
        "Calibração SSDI para óleo sem tratamento, como na página SSDI",
    "Water jet · reduction factor dR": "Jato d'água · fator de redução dR",
    "One global fit of C and D for every oil": "Um único ajuste global de C e D para todos os óleos",
    "Oil-wise factor for this oil": "Fator próprio deste óleo",
    "Global C·D": "C·D global",
    "Oil-wise k": "k por óleo",
    "Coefficient C": "Coeficiente C",
    "Coefficient D": "Coeficiente D",
    "Oil factor k": "Fator do óleo k",
    "Not loaded": "Não carregada",
    "Oil-wise factors have not been tested; every oil uses the global fit.":
        "Os fatores por óleo não foram testados; todos os óleos usam o ajuste global.",
    "Oil-wise factors were tested and not chosen for any oil: on held-out experiments they had a higher error than the global fit for {worse} of {total} oils.":
        "Os fatores por óleo foram testados e não foram escolhidos para nenhum óleo: nos experimentos deixados de fora, o erro foi maior que o do ajuste global em {worse} de {total} óleos.",
    "An oil-wise factor is used for {chosen} of {total} oils; the others use the global fit.":
        "Um fator por óleo é usado em {chosen} de {total} óleos; os demais usam o ajuste global.",
    # SSMD water jet
    "Water jet": "Jato d'água",
    "New in SSMD": "Novo no SSMD",
    "The SSMD water jet that hits the release. Its momentum sets the reduction factor.":
        "O jato d'água do SSMD que atinge o vazamento. O momento dele define o fator de redução.",
    "Set the water flow by": "Informar a vazão de água por",
    "Ratio to oil flow": "Razão à vazão de óleo",
    "Water flow rate": "Vazão de água",
    "Water-to-oil ratio": "Razão água/óleo",
    "Water-jet nozzle diameter": "Diâmetro do bocal do jato d'água",
    "water-jet nozzle diameter": "diâmetro do bocal do jato d'água",
    "water flow rate": "vazão de água",
    "water-to-oil ratio": "razão água/óleo",
    "Stays fixed if you change the oil flow; the ratio is recalculated.":
        "Fica fixa se você mudar a vazão de óleo; a razão é recalculada.",
    "Laboratory tests used {low}–{high} % of the oil flow.":
        "Os testes de laboratório usaram {low}–{high} % da vazão de óleo.",
    "Above the {low}–{high} % tested in the laboratory.": "Acima dos {low}–{high} % testados em laboratório.",
    "Below the {low}–{high} % tested in the laboratory.": "Abaixo dos {low}–{high} % testados em laboratório.",
    "DERIVED": "CALCULADOS",
    "Jet velocity": "Velocidade do jato",
    "Momentum amplification": "Amplificação de momento",
    "× oil": "× óleo",
    "Fill in the oil and release inputs to see the jet velocity and momentum.":
        "Preencha as entradas do óleo e da liberação para ver a velocidade do jato e o momento.",
    "The jet water is taken at 1000 kg/m³, as in the laboratory model.":
        "A água do jato é considerada a 1000 kg/m³, como no modelo de laboratório.",
    # SSMD stability
    "with the water jet": "com o jato d'água",
    "Mechanical dispersion (SSMD): dmax = 3.3 × dP and the F95 selected for SSMD.":
        "Dispersão mecânica (SSMD): dmax = 3.3 × dP e o F95 selecionado para o SSMD.",
    "Off. The D50 shown is the SSMD prediction.": "Desligada. O D50 mostrado é a previsão do SSMD.",
    # SSMD prediction panel
    "SSMD prediction": "Predição SSMD",
    "Median droplet diameter with the water jet, next to the untreated jet.":
        "Diâmetro mediano de gotas com o jato d'água, ao lado do jato sem tratamento.",
    "Untreated jet D50": "D50 do jato sem tratamento",
    "Reduction factor dR": "Fator de redução dR",
    "With the water jet": "Com o jato d'água",
    "Water jet: {name}": "Jato d'água: {name}",
    "Untreated jet: {name}": "Jato sem tratamento: {name}",
    "WATER-JET EFFECT": "EFEITO DO JATO D'ÁGUA",
    "Momentum amplification M": "Amplificação de momento M",
    "Momentum response (η·M)^−3/5": "Resposta ao momento (η·M)^−3/5",
    "Oil property factor": "Fator de propriedades do óleo",
    "Weber number, untreated jet": "Número de Weber, jato sem tratamento",
    "The SSMD calibration is not available.": "A calibração do SSMD não está disponível.",
    "Outside the laboratory range": "Fora da faixa de laboratório",
    "Extrapolated: {issues}. The SSMD correlation has not been validated at field scale.":
        "Extrapolação: {issues}. A correlação do SSMD não foi validada em escala de campo.",
    "release nozzle {value} mm (lab {low}–{high} mm)": "bocal de liberação de {value} mm (laboratório: {low}–{high} mm)",
    "water-jet nozzle {value} mm (lab {low}–{high} mm)": "bocal do jato d'água de {value} mm (laboratório: {low}–{high} mm)",
    "water-to-oil ratio {value} % (lab {low}–{high} %)": "razão água/óleo de {value} % (laboratório: {low}–{high} %)",
    "Nozzles and water-to-oil ratio are within the laboratory range. Other operating conditions may still be outside the calibration domain.":
        "Os bocais e a razão água/óleo estão dentro da faixa de laboratório. Outras condições operacionais ainda podem estar fora do domínio de calibração.",
    # SSMD batch
    "Upscaling App | SSMD Batch": "Upscaling App | Lote SSMD",
    "SSMD batch": "Lote SSMD",
    "Predict the SSMD D50 for several oils at once, with the same release and water jet.":
        "Preveja o D50 do SSMD para vários óleos de uma vez, com a mesma liberação e o mesmo jato d'água.",
    "Untreated jet · SSDI A/B": "Jato sem tratamento · A/B do SSDI",
    "Automatic per oil": "Automática por óleo",
    "Global C·D · every oil": "C·D global · todos os óleos",
    "Water-to-oil ratio {value} %.": "Razão água/óleo de {value} %.",
    "Applied to every row with the SSMD mechanism: dmax = 3.3 × dP and the F95 selected for SSMD.":
        "Vale para todas as linhas, com o mecanismo SSMD: dmax = 3.3 × dP e o F95 selecionado para o SSMD.",
    "Automatic uses the laboratory selection for each oil. Custom oils never get an oil-specific F95.":
        "O automático usa a seleção de laboratório para cada óleo. Óleos customizados nunca recebem um F95 próprio.",
    "IFT is the untreated value. The untreated D50 uses each oil’s automatic SSDI calibration.":
        "A IFT é a do óleo sem tratamento. O D50 sem tratamento usa a calibração SSDI automática de cada óleo.",
    "Untreated D50 · mm": "D50 sem tratamento · mm",
    "SSMD {value}": "SSMD {value}",
    "Exports one row per oil: inputs, calibrations used, untreated D50, dR, SSMD D50 and status.":
        "Exporta uma linha por óleo: entradas, calibrações usadas, D50 sem tratamento, dR, D50 do SSMD e status.",
}

_TRANSLATIONS = {"en": {}, "pt_BR": _PT_BR}

_current = DEFAULT_LANGUAGE


def set_language(code: str) -> None:
    global _current
    if code not in LANGUAGES:
        raise ValueError(f"Unsupported language: {code}")
    _current = code


def current_language() -> str:
    return _current


def tr(text: str, **values) -> str:
    """Translate ``text`` into the current language and fill ``{placeholders}``."""
    translated = _TRANSLATIONS[_current].get(text, text)
    return translated.format(**values) if values else translated
