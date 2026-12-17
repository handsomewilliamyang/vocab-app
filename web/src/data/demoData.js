/**
 * 內建精選展示題庫（當尚未綁定 Google Apps Script 雲端網址時自動啟用，
 * 讓老師與學生一開啟即可體驗 0 延遲 3D 翻卡、拼字王、專家克漏字與口說王 60 秒即時評分）
 */
export const DEMO_VOCAB = {
  '國中部': [
    {
      id: '1', word: 'curious', phonetic: '/ˈkjʊriəs/', part_of_speech: 'adj.',
      definition: '好奇的；求知慾強的',
      advanced_sentence: 'Wanting to know or learn more about something.',
      basic_sentence: 'The curious student asked three great questions after class.',
      collocations: 'be curious about / curious mind',
      unit_tag: '國一上 > 第一課', srs_stage: 0,
    },
    {
      id: '2', word: 'encourage', phonetic: '/ɪnˈkɜːrɪdʒ/', part_of_speech: 'v.',
      definition: '鼓勵；激勵',
      advanced_sentence: 'To give someone support, confidence, or hope to do something.',
      basic_sentence: 'My teacher always encourages us to speak English aloud.',
      collocations: 'encourage sb. to do sth. / encourage growth',
      unit_tag: '國一上 > 第一課', srs_stage: 0,
    },
    {
      id: '3', word: 'challenge', phonetic: '/ˈtʃælɪndʒ/', part_of_speech: 'n.',
      definition: '挑戰；難題',
      advanced_sentence: 'Something new and difficult that tests your ability and effort.',
      basic_sentence: 'Learning a new language is an exciting challenge.',
      collocations: 'face a challenge / accept a challenge',
      unit_tag: '國一上 > 第一課', srs_stage: 0,
    },
    {
      id: '4', word: 'habit', phonetic: '/ˈhæbɪt/', part_of_speech: 'n.',
      definition: '習慣',
      advanced_sentence: 'Something that you do often and regularly, sometimes without thinking.',
      basic_sentence: 'Reading for ten minutes before bed is a healthy habit.',
      collocations: 'form a habit / break a habit / daily habit',
      unit_tag: '國一上 > 第一課', srs_stage: 0,
    },
    {
      id: '5', word: 'protect', phonetic: '/prəˈtekt/', part_of_speech: 'v.',
      definition: '保護；防護',
      advanced_sentence: 'To keep someone or something safe from harm, damage, or danger.',
      basic_sentence: 'We should protect the ocean by using fewer plastic bags.',
      collocations: 'protect from / protect the environment',
      unit_tag: '國一上 > 第二課', srs_stage: 0,
    },
    {
      id: '6', word: 'discover', phonetic: '/dɪˈskʌvər/', part_of_speech: 'v.',
      definition: '發現；發覺',
      advanced_sentence: 'To find information, a place, or an object for the first time.',
      basic_sentence: 'Scientists discovered a new species of frog in the rainforest.',
      collocations: 'discover the truth / newly discovered',
      unit_tag: '國一上 > 第二課', srs_stage: 0,
    },
    {
      id: '7', word: 'grateful', phonetic: '/ˈɡreɪtfl/', part_of_speech: 'adj.',
      definition: '感激的；感謝的',
      advanced_sentence: 'Feeling or showing thanks for something kind someone did.',
      basic_sentence: 'I am deeply grateful for all the help you gave me.',
      collocations: 'be grateful to sb. / be grateful for sth.',
      unit_tag: '國一上 > 第二課', srs_stage: 0,
    },
    {
      id: '8', word: 'adventure', phonetic: '/ədˈventʃər/', part_of_speech: 'n.',
      definition: '冒險；奇遇',
      advanced_sentence: 'An unusual, exciting, and possibly dangerous journey or experience.',
      basic_sentence: 'Our summer camping trip turned into an unforgettable adventure.',
      collocations: 'go on an adventure / sense of adventure',
      unit_tag: '國一上 > 第二課', srs_stage: 0,
    },
  ],
  '高中部': [
    {
      id: '1', word: 'resilient', phonetic: '/rɪˈzɪliənt/', part_of_speech: 'adj.',
      definition: '有韌性的；能迅速恢復的',
      advanced_sentence: 'Able to recover quickly after facing difficulty, shock, or change.',
      basic_sentence: 'Resilient learners treat mistakes as stepping stones to mastery.',
      collocations: 'emotionally resilient / resilient economy',
      unit_tag: '高一上 > 第一課', srs_stage: 0,
    },
    {
      id: '2', word: 'inevitable', phonetic: '/ɪnˈevɪtəbl/', part_of_speech: 'adj.',
      definition: '不可避免的；必然發生的',
      advanced_sentence: 'Certain to happen and impossible to prevent or avoid.',
      basic_sentence: 'With rapid technology growth, changes in the job market are inevitable.',
      collocations: 'an inevitable result / seem inevitable',
      unit_tag: '高一上 > 第一課', srs_stage: 0,
    },
    {
      id: '3', word: 'perspective', phonetic: '/pərˈspektɪv/', part_of_speech: 'n.',
      definition: '觀點；視角',
      advanced_sentence: 'A particular way of viewing or thinking about a situation.',
      basic_sentence: 'Traveling abroad gave her a fresh perspective on daily life.',
      collocations: 'from my perspective / gain perspective',
      unit_tag: '高一上 > 第一課', srs_stage: 0,
    },
    {
      id: '4', word: 'sustainable', phonetic: '/səˈsteɪnəbl/', part_of_speech: 'adj.',
      definition: '永續的；可持續的',
      advanced_sentence: 'Able to continue over a long period without damaging the environment.',
      basic_sentence: 'Cities around the world are investing in sustainable energy sources.',
      collocations: 'sustainable development / sustainable energy',
      unit_tag: '高一上 > 第一課', srs_stage: 0,
    },
    {
      id: '5', word: 'elaborate', phonetic: '/ɪˈlæbəreɪt/', part_of_speech: 'v.',
      definition: '詳盡闡述；詳細說明',
      advanced_sentence: 'To add more details or explain something more fully.',
      basic_sentence: 'Could you elaborate on how this new study method works?',
      collocations: 'elaborate on a point / elaborate further',
      unit_tag: '高一上 > 第二課', srs_stage: 0,
    },
    {
      id: '6', word: 'breakthrough', phonetic: '/ˈbreɪkθruː/', part_of_speech: 'n.',
      definition: '重大突破；進展',
      advanced_sentence: 'An important sudden discovery or development that solves a hard problem.',
      basic_sentence: 'Researchers celebrated a major breakthrough in clean battery design.',
      collocations: 'make a breakthrough / scientific breakthrough',
      unit_tag: '高一上 > 第二課', srs_stage: 0,
    },
  ],
  'TOEIC': [
    {
      id: '1', word: 'itinerary', phonetic: '/aɪˈtɪnəreri/', part_of_speech: 'n.',
      definition: '行程表；旅行計畫',
      advanced_sentence: 'A detailed plan or schedule of places to visit during a trip.',
      basic_sentence: 'Please review the attached flight itinerary before Friday afternoon.',
      collocations: 'travel itinerary / follow an itinerary',
      unit_tag: '旅遊篇 > 第一課', srs_stage: 0,
    },
    {
      id: '2', word: 'reimburse', phonetic: '/ˌriːɪmˈbɜːrs/', part_of_speech: 'v.',
      definition: '報銷；償還費用',
      advanced_sentence: 'To pay back money to someone who spent it on behalf of a company.',
      basic_sentence: 'The company will reimburse all approved business travel expenses.',
      collocations: 'reimburse expenses / be reimbursed for',
      unit_tag: '公司篇 > 第一課', srs_stage: 0,
    },
    {
      id: '3', word: 'accommodate', phonetic: '/əˈkɑːmədeɪt/', part_of_speech: 'v.',
      definition: '容納；配合滿足需求',
      advanced_sentence: 'To provide space for people or adjust plans to meet someone’s needs.',
      basic_sentence: 'The conference hall can accommodate up to three hundred guests.',
      collocations: 'accommodate a request / accommodate guests',
      unit_tag: '旅館篇 > 第一課', srs_stage: 0,
    },
    {
      id: '4', word: 'schedule', phonetic: '/ˈskedʒuːl/', part_of_speech: 'v.',
      definition: '排定；安排時間',
      advanced_sentence: 'To arrange for an event or meeting to happen at a particular time.',
      basic_sentence: 'We scheduled the client presentation for ten o’clock tomorrow morning.',
      collocations: 'ahead of schedule / behind schedule / on schedule',
      unit_tag: '公司篇 > 第一課', srs_stage: 0,
    },
    {
      id: '5', word: 'complimentary', phonetic: '/ˌkɑːmplɪˈmentri/', part_of_speech: 'adj.',
      definition: '免費贈送的',
      advanced_sentence: 'Provided free of charge as a polite service to customers.',
      basic_sentence: 'Every hotel room includes complimentary high-speed Wi-Fi and breakfast.',
      collocations: 'complimentary breakfast / complimentary shuttle',
      unit_tag: '旅館篇 > 第一課', srs_stage: 0,
    },
  ],
};

export const DEMO_PASSAGES = {
  '國中部': [
    {
      id: '1',
      title: '生活',
      text: 'Last month, Mia wanted to build a healthy reading [[habit]]. At first, it was a big [[challenge]] because she [[used|use|using|uses]] to play games after school. Her English teacher [[encouraged]] her to read just one short story every night. Soon, Mia became [[curious]] about science and nature, and she [[has learned|learn|learning|learned]] over eighty new words so far!',
    },
  ],
  '高中部': [
    {
      id: '1',
      title: '科學',
      text: 'In an era of rapid climate shifts, building [[sustainable]] cities is no longer optional—it is [[inevitable]]. Scientists recently announced a major [[breakthrough]] in solar storage, offering a hopeful [[perspective]] for urban planners. To stay [[resilient]] under extreme weather, communities must also [[elaborate]] clear long-term policies.',
    },
  ],
  'TOEIC': [
    {
      id: '1',
      title: '旅遊',
      text: 'Dear Ms. Lin, thank you for booking with Harbor View Hotel. Our largest meeting room can easily [[accommodate]] your team of forty guests. All attendees will receive [[complimentary]] coffee service during breaks. Please send us your updated [[itinerary]] before Monday so we can [[schedule]] the airport shuttle. Any approved transit fees [[will be reimbursed|reimburse|reimbursing|reimbursed]] upon checkout.',
    },
  ],
};
