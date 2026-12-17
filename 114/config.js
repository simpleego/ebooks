// 이북 설정: 이 파일만 고치면 제목, 페이지 수, 목차, 버튼을 바꿀 수 있습니다.
window.BOOK_CONFIG = {
  title: "충남의회 소식지 Vol.114",
  description: "도민이 체감하는 변화, 실천하는 의회",
  totalPages: 88,
  pageWidth: 1800,
  pageHeight: 2229,
  pagePath: "files/pages/",   // 1.jpg, 2.jpg ...
  thumbPath: "files/thumb/",
  homeUrl: "http://council.chungnam.go.kr",
  downloadUrl: "",            // PDF 다운로드를 허용하려면 PDF 경로를 넣으세요 (예: "files/book.pdf")
  autoPlaySeconds: 4,
  flipSound: true,
  toc: [
    { title: "표지", page: 1 },
    { title: "차례", page: 2 },
    { title: "신뢰의정", page: 5, children: [
      { title: "개회사", page: 6 },
      { title: "다움갤러리", page: 8 },
      { title: "핫이슈", page: 10 },
      { title: "만화로 보는 의회", page: 20 }
    ]},
    { title: "상생의정", page: 23, children: [
      { title: "5분 발언", page: 24 },
      { title: "의회 용어 그것이 궁금하다", page: 34 },
      { title: "도정·교육행정 질문", page: 35 },
      { title: "알아두면 든든한 조례", page: 48 }
    ]},
    { title: "소통의정", page: 51, children: [
      { title: "상임위원회", page: 52 },
      { title: "의정토론회", page: 64 },
      { title: "아는 만큼 보인다", page: 78 },
      { title: "표지이야기", page: 80 },
      { title: "충남지역상담소", page: 85 },
      { title: "충청남도의회 운영 기본 계획", page: 86 }
    ]}
  ]
};
