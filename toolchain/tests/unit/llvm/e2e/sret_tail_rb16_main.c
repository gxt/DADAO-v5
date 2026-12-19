extern int check_sret_tail(void);

int main(void) { return check_sret_tail() == 0 ? 0 : 1; }
