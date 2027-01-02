"""Reviewed translations keyed by exact source, never URL or previous edition."""
import re

TITLES = {
    "Trump says the U.S. has launched airstrikes against Iran": "特朗普称美国已对伊朗发动空袭",
    "US, Israel launch new airstrikes against Iran after months-long lull in fighting": "战事沉寂数月后，美以再次对伊朗发动空袭",
    "U.S., Israel launch airstrikes on Iran targeting Iranian supreme leader": "美以空袭伊朗，目标包括伊朗最高领袖",
    "US and Israel launch airstrikes against Iran as Trump reignites conflict": "美国和以色列空袭伊朗，特朗普重燃战火",
    "US, Israel Resume Large-Scale Airstrikes on Iran": "美以恢复对伊朗的大规模空袭",
    "Colombia Air Strike on Armed Group Kills 31": "哥伦比亚空袭武装组织，造成31人死亡",
    "Iran war live: US, Israel launch air strikes as blasts rock Iran": "伊朗战事实时更新：美以发动空袭，伊朗多地传出爆炸声",
    "Yemen's Houthi-run Al Masirah TV says 11 killed in Saudi airstrike north of Sanaa": "也门胡塞武装运营的马西拉电视台称，沙特在萨那以北空袭致11人死亡",
    "Los Lobos co-founder Louie Perez dead at 73": "Los Lobos 乐队联合创始人路易·佩雷斯去世，享年73岁",
    "29 dead or wounded as Colombia strikes ‘narco-terrorist’ targets, president says": "哥伦比亚总统称打击“毒品恐怖主义”目标造成29人死伤",
    "US chip curbs on China set to become law, risking renewed trade tensions": "美国对华芯片限制措施即将成为法律，贸易紧张局势或再升级",
    "Inside the Cuban military drone facility hit by US airstrikes": "探访遭美国空袭的古巴军用无人机设施",
    "EEUU e Israel lanzan una nueva oleada de bombardeos contra Irán": "美国和以色列对伊朗发动新一轮轰炸",
    "De la Espriella anuncia un bombardeo contra las Autodefensas Conquistadoras de la Sierra Nevada que deja al menos “31 narcoterroristas muertos” en La Guajira": "德拉埃斯普列利亚称，哥伦比亚在拉瓜希拉空袭准军事组织，至少31名被其称为“毒品恐怖分子”的人员死亡",
    "Colombia: De la Espriella ordena un bombardeo contra un grupo paramilitar que deja al menos 29 muertos": "哥伦比亚：德拉埃斯普列利亚下令空袭准军事组织，至少29人死亡",
    "Cuba’s Drone Program Reflects Its Rulers’ Evolving Guerrilla Mindset": "古巴无人机计划折射出其领导层游击战思维的变化",
    "Cuba’s Critical Minerals Come Under Scrutiny After U.S. Strike": "美国发动打击后，古巴关键矿产受到关注",
    "Russia Doubles Attacks on Naftogaz Facilities to 506 in 2026": "2026年俄罗斯对乌克兰国家石油天然气公司设施的袭击增至506次，较上年翻了一倍多",
    "Comelec: Sara Duterte can file COC for 2028, but conviction stands": "菲律宾选举委员会：萨拉·杜特尔特可提交2028年参选资格文件，但定罪判决仍有效",
    "Taiwan vice president made rare visit to Austria": "台湾地区副领导人罕见访问奥地利",
    "Trump Meets National-Security Team on Iran as Potential Strikes Loom": "特朗普与美国国家安全团队商讨伊朗局势，军事打击可能临近",
    "Magnitude 6 earthquake strikes off Indonesia's Java island": "印度尼西亚爪哇岛附近海域发生6级地震",
    "One killed and two injured in Russian attack on car in Sloviansk during New Year ceasefire": "新年停火期间，俄军在斯洛维扬斯克袭击一辆汽车，致1死2伤",
    "A Page in the History Book Kazakhstan Would Have Us Forget": "哈萨克斯坦希望我们忘记的那段历史"
}
SUMMARIES = {
    "President Donald Trump warned Tehran the U.S. would obliterate its infrastructure if the regime retaliates by targeting regional energy assets.": "特朗普警告伊朗，如果伊朗袭击该地区的能源设施作为报复，美国将摧毁伊朗的基础设施。",
    "US president Donald Trump warns that Iran's energy infrastructure and economy will be obliterated if Iran attacks regional energy targets.": "特朗普警告称，若伊朗袭击地区能源目标，伊朗的能源基础设施和经济将遭到毁灭性打击。",
    "The strikes in Mashhad and Tehran come after President Trump said Iran was \"misbehaving\" and he was considering further military action.": "此次空袭涉及马什哈德和德黑兰。此前特朗普称伊朗“行为不当”，并表示正在考虑进一步行动。",
    "US president announces ‘missile, aerial, and drone attack’ as Iran reports explosions in Tehran and Mashhad Middle East crisis live The US and Israel launched a new campaign of airstrikes on Iran early on Saturday morning, resuming major military operations in the 10-month-old conflict and prompting a barrage of missiles launched by Tehran at Israel. Donald Trump confirmed the new offensive on social media. Continue reading...": "美国总统宣布发动导弹、空中和无人机袭击。伊朗方面报告称，德黑兰和马什哈德传出爆炸声。",
    "The US and Israel launch air strikes on Iran as explosions rock cities across the country, including Tehran.": "美国和以色列对伊朗发动空袭，包括德黑兰在内的多座城市传出爆炸声。",
    "Jan 1 (Reuters) - Eleven people were killed and 17 wounded in what Yemen's Houthi-run Al Masirah TV said was a Saudi airstrike on housing at a cement factory north of the capital, Sanaa, on Friday. The Saudi government media office did not immediately respond to a request for comment. Video from Al Masirah verified by Reuters showed the aftermath of a strike in Amran, Yemen, with bodies visible and crowds gathered around heavily damaged structures and debr": "据胡塞武装运营的马西拉电视台报道，沙特在萨那以北发动空袭，造成11人死亡、17人受伤。",
    "Russia attacked facilities of Ukraine’s state energy company Naftogaz 506 times in 2026, up 121% from 229 in 2025, acting CEO Serhii Fedorenko said. Emergency crews responded more than 4,000 times and restored gas to over 105,000 households. Naftogaz imported 2.1 billion cubic meters of gas in 2026. Nearly 400 million cubic meters came through LNG terminals in Poland, Lithuania and Greece.": "据该公司代理首席执行官介绍，俄罗斯对公司设施的袭击从2025年的229次增至2026年的506次，增幅约121%。",
    "The war will mark its fifth anniversary in February with no sign the fighting is coming to an end, despite occasional compromises.": "这场战争将在2月满五年。尽管各方偶有妥协，战斗仍无结束迹象。"
}

def phase(title):
    if re.search(r'\b(?:may|could|might|mulls?|plans?|weighs?|potential|not|denies|if|would|possible|fears?)\b|可能|考虑|否认',title,re.I):
        return 'preview' if re.search('strike|air raid|空袭|军事打击',title,re.I) else ''
    if re.search(r'\b(?:launch(?:es|ed)?|resume[sd]?|conduct(?:ed|s)?)\b.{0,28}\b(?:air ?strikes?|military strikes?|major strikes?)\b|发动.{0,10}空袭|lanzan .{0,25}bombardeos',title,re.I):
        return 'strike'
    return ''

def music(title):
    return bool(re.search(r'Los Lobos|\b(?:singer|songwriter|guitarist|drummer|musician|rock band|rapper)\b|乐队|歌手',title,re.I) and re.search(r'\b(?:dies|dead|died|passes away)\b|去世|逝世',title,re.I))

def review(row):
    for key, fixes in [('title',TITLES),('summary',SUMMARIES)]:
        src=row.get(key) or ''
        dest=key+'_zh'
        value=fixes.get(src,row.get(dest))
        if not value:
            continue
        if 'Sloviansk' in src:
            value=value.replace('斯洛维尼亚斯克','斯洛维扬斯克')
        if re.search(r'national[- ]security team on Iran',src,re.I) and 'Trump' in src:
            value=value.replace('伊朗国家安全团队','美国国家安全团队（讨论伊朗问题）')
        if 'Naftogaz' in src and 'attacked' in src and 'in 2026' in src:
            value=value.replace('将袭击','袭击了').replace('将增加','已增加')
        row[dest]=value
